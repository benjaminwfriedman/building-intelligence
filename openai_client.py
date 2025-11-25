import json
import base64
import logging
from typing import Optional, Dict, Any, List
from openai import OpenAI
from config import Config
# PositionedCrop import moved to method level to avoid cv2 dependency

logger = logging.getLogger(__name__)

class OpenAIClient:
    def __init__(self):
        self.client = OpenAI(
            api_key=Config.OPENAI_API_KEY,
            base_url="https://api.openai.com/v1"
        )
        self.gpt5_model = Config.GPT5_MODEL
        self.gpt4o_mini_model = Config.GPT4O_MINI_MODEL
    
    def analyze_diagram_multi_pass(self, 
                                 full_image_base64: str, 
                                 positioned_crops: List[Any],
                                 text_content: Optional[str] = None) -> Dict[str, Any]:
        """
        Multi-pass analysis with global context + detailed crops.
        
        Args:
            full_image_base64: Base64 encoded full image
            positioned_crops: List of enhanced crops with position data
            text_content: Optional extracted text content
            
        Returns:
            Integrated scene graph from multi-pass analysis
        """
        try:
            # Pass 1: Global context analysis
            logger.info("Starting Pass 1: Global context analysis")
            global_context = self._analyze_global_context(full_image_base64, text_content)
            
            # Pass 2: Detailed crop analysis
            logger.info(f"Starting Pass 2: Analyzing {len(positioned_crops)} detailed crops")
            crop_analyses = []
            for i, crop in enumerate(positioned_crops):
                crop_analysis = self._analyze_positioned_crop(crop, global_context)
                crop_analyses.append(crop_analysis)
                logger.info(f"Completed crop {i+1}/{len(positioned_crops)}")
            
            # Pass 3: Integration analysis
            logger.info("Starting Pass 3: Integration analysis")
            integrated_result = self._integrate_multi_pass_results(
                global_context, crop_analyses, positioned_crops
            )
            
            return integrated_result
            
        except Exception as e:
            logger.error(f"Multi-pass analysis failed: {e}")
            # Fallback to original single-pass analysis
            logger.info("Falling back to single-pass analysis")
            return self.analyze_diagram_with_gpt5(full_image_base64, text_content)
    
    def analyze_diagram_with_gpt5(self, image_base64: str, text_content: Optional[str] = None) -> Dict[str, Any]:
        system_prompt = """You are an expert in analyzing engineering diagrams and creating scene graphs. 
        Your task is to extract a comprehensive scene graph from the provided engineering diagram.
        
        Analyze the diagram and identify:
        1. Components (pipes, fixtures, valves, fittings, etc.)
        2. Spatial relationships (connections, above/below, parallel, etc.)
        3. Properties (materials, dimensions, flow directions)
        4. Hierarchical structure (floors, zones, systems)
        
        Return a JSON object with this structure:
        {
            "title": "Brief description of the diagram",
            "components": [
                {
                    "id": "unique_identifier",
                    "type": "pipe|fixture|connector|vent|valve|fitting",
                    "name": "descriptive_name",
                    "properties": {
                        "material": "cast_iron|abs|pvc|copper|galvanized|lead|brass",
                        "diameter": "size_in_inches",
                        "length": "length_if_visible",
                        "flow_direction": "direction_if_applicable"
                    },
                    "position": {"x": 0, "y": 0},
                    "dimensions": {"width": 0, "height": 0}
                }
            ],
            "relationships": [
                {
                    "source_id": "component_id",
                    "target_id": "component_id", 
                    "type": "CONNECTS_TO|ABOVE|BELOW|CONTAINS|FLOWS_TO|SUPPORTS|PARALLEL_TO",
                    "properties": {"distance": "if_measurable", "angle": "if_applicable"}
                }
            ],
            "metadata": {
                "diagram_type": "plumbing|electrical|mechanical|structural",
                "scale": "if_visible",
                "floor_level": "if_applicable",
                "building_zone": "if_applicable"
            }
        }
        
        Be thorough and precise. Include all visible components and their relationships."""
        
        user_prompt = "Analyze this engineering diagram and create a comprehensive scene graph as specified."
        if text_content:
            user_prompt += f"\n\nAdditional text content extracted from document:\n{text_content[:1000]}"
        
        try:
            logger.info(f"Making GPT-5 request with model: {self.gpt5_model}")
            logger.info(f"Image data length: {len(image_base64)} characters")
            
            response = self.client.chat.completions.create(
                model=self.gpt5_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": user_prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{image_base64}",
                                    "detail": "high"
                                }
                            }
                        ]
                    }
                ],
                temperature=0.1,
                max_completion_tokens=4000
            )
            
            content = response.choices[0].message.content
            
            # Check if content is None or empty
            if not content:
                logger.error("GPT-5 returned empty content, trying with simpler prompt")
                # Try with a simpler, more direct prompt
                simple_response = self.client.chat.completions.create(
                    model="gpt-4o",  # Fallback to GPT-4o
                    messages=[
                        {"role": "system", "content": "You are an expert in analyzing engineering diagrams. Extract key components and relationships in simple JSON format."},
                        {
                            "role": "user",
                            "content": [
                                {"type": "text", "text": "Analyze this engineering diagram and list the main components with their connections in JSON format."},
                                {
                                    "type": "image_url",
                                    "image_url": {
                                        "url": f"data:image/png;base64,{image_base64}",
                                        "detail": "low"  # Use lower detail for fallback
                                    }
                                }
                            ]
                        }
                    ],
                    temperature=0.1,
                    max_completion_tokens=2000
                )
                content = simple_response.choices[0].message.content
                if not content:
                    raise ValueError("Both GPT-5 and GPT-4o returned empty responses")
            
            logger.info(f"Raw GPT-5 response length: {len(content)} characters")
            logger.info(f"Raw GPT-5 response preview: {content[:200]}...")
            
            # Parse JSON response
            try:
                # Try to extract JSON from response if wrapped in markdown
                if "```json" in content.lower():
                    json_start = content.lower().find("```json") + 7
                    json_end = content.find("```", json_start)
                    if json_end == -1:
                        # No closing ```, take rest of content
                        json_content = content[json_start:].strip()
                    else:
                        json_content = content[json_start:json_end].strip()
                    
                    logger.info(f"Extracted JSON from markdown: {len(json_content)} chars")
                    scene_data = json.loads(json_content)
                    
                elif "```" in content:
                    # Handle case where it's wrapped in code blocks without json tag
                    json_start = content.find("```") + 3
                    json_end = content.rfind("```")
                    if json_end == -1 or json_end <= json_start:
                        # No closing ```, take rest of content
                        json_content = content[json_start:].strip()
                    else:
                        json_content = content[json_start:json_end].strip()
                    
                    logger.info(f"Extracted JSON from code block: {len(json_content)} chars")
                    scene_data = json.loads(json_content)
                    
                else:
                    # Try direct parsing
                    logger.info("Attempting direct JSON parsing")
                    scene_data = json.loads(content.strip())
                
                logger.info(f"GPT-5 analysis completed: {len(scene_data.get('components', []))} components")
                return scene_data
                
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse GPT-5 JSON response: {e}")
                logger.error(f"Full content ({len(content)} chars): {content}")
                logger.error(f"Attempted to parse: {json_content if 'json_content' in locals() else 'direct content'}")
                raise ValueError(f"Could not parse JSON from GPT-5 response: {e}")
                
        except Exception as e:
            logger.error(f"GPT-5 analysis failed: {e}")
            raise
    
    def analyze_diagram_simple(self, image_base64: str, text_content: Optional[str] = None) -> Dict[str, Any]:
        """Simple single-image analysis - based on successful test_gpt_suggested.py approach"""
        
        system_prompt = """You are an expert in analyzing engineering diagrams and creating scene graphs.

Your task:
1. Analyze the engineering diagram in the image.
2. Identify components, pipes, stacks, fixtures, valves, and their specifications.
3. Identify spatial/connection relationships (connects_to, drains_to, flows_to, above, below, parallel_to).
4. Output ONLY a JSON scene graph with "components" and "relationships" lists.
5. The JSON should be complete and accurate for engineering analysis.

Do not add commentary. Only output JSON."""
        
        user_prompt = "Analyze this engineering diagram and create a comprehensive scene graph."
        if text_content:
            user_prompt += f"\n\nAdditional text content: {text_content[:200]}"
        
        try:
            logger.info(f"Simple analysis with gpt-4o")
            
            response = self.client.chat.completions.create(
                model="gpt-4o",  # Use GPT-4o for better analysis quality
                messages=[
                    {"role": "system", "content": system_prompt},
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": user_prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{image_base64}",
                                    "detail": "high"  # High detail for complete analysis
                                }
                            }
                        ]
                    }
                ],
                temperature=0.0,  # Deterministic like the successful test
                max_completion_tokens=2000
            )
            
            content = response.choices[0].message.content
            if not content:
                raise ValueError("Empty response from simple analysis")
            
            # Parse the response
            scene_data = self._parse_simple_response(content)
            logger.info(f"Simple analysis completed: {len(scene_data.get('components', []))} components")
            
            return scene_data
            
        except Exception as e:
            logger.error(f"Simple analysis failed: {e}")
            raise
    
    def _parse_simple_response(self, content: str) -> Dict[str, Any]:
        """Parse simple analysis response and convert to standard format"""
        try:
            # Extract JSON from response
            if "```json" in content.lower():
                json_start = content.lower().find("```json") + 7
                json_end = content.find("```", json_start)
                if json_end == -1:
                    json_content = content[json_start:].strip()
                else:
                    json_content = content[json_start:json_end].strip()
            elif "```" in content:
                json_start = content.find("```") + 3
                json_end = content.rfind("```")
                if json_end == -1 or json_end <= json_start:
                    json_content = content[json_start:].strip()
                else:
                    json_content = content[json_start:json_end].strip()
            else:
                json_content = content.strip()
            
            raw_data = json.loads(json_content)
            
            # Convert to our standard format
            components = []
            if 'nodes' in raw_data:
                # Handle nodes format from successful test
                for node in raw_data['nodes']:
                    component = {
                        'id': node.get('id', f"comp_{len(components)}"),
                        'type': node.get('type', 'unknown'),
                        'name': node.get('name', 'Unknown'),
                        'properties': {
                            key: value for key, value in node.items() 
                            if key not in ['id', 'type', 'name']
                        },
                        'position': {'x': 0, 'y': 0},  # No position from simple analysis
                        'dimensions': {'width': 0, 'height': 0}
                    }
                    components.append(component)
            elif 'components' in raw_data:
                # Handle components format
                components = raw_data['components']
            
            relationships = []
            if 'relationships' in raw_data:
                for rel in raw_data['relationships']:
                    relationship = {
                        'source_id': rel.get('from', rel.get('source_id', '')),
                        'target_id': rel.get('to', rel.get('target_id', '')),
                        'type': rel.get('type', 'CONNECTS_TO').upper(),
                        'properties': {
                            key: value for key, value in rel.items()
                            if key not in ['from', 'to', 'source_id', 'target_id', 'type']
                        }
                    }
                    relationships.append(relationship)
            
            return {
                'title': 'Engineering Diagram Analysis',
                'components': components,
                'relationships': relationships,
                'metadata': {
                    'analysis_method': 'simple_single_image',
                    'component_count': len(components),
                    'relationship_count': len(relationships)
                }
            }
            
        except Exception as e:
            logger.error(f"Failed to parse simple response: {e}")
            raise
    
    def _analyze_global_context(self, image_base64: str, text_content: Optional[str] = None) -> Dict[str, Any]:
        """
        Pass 1: Analyze the full image for global context and overall structure.
        """
        system_prompt = """
        You are an architecture, engineering and construction assistant - you interperate drawings and provide descriptions about all the componants and connections in the diagram. 
        """
        
        user_prompt = "Please describe the following diagram."
        if text_content:
            user_prompt += f"\n\nAdditional text content: {text_content[:500]}"
        
        response = self.client.chat.completions.create(
            model='chatgpt-4o-latest',  # Use mini for global analysis
            messages=[
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": user_prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{image_base64}",
                                "detail": "low"  # Low detail for global context
                            }
                        }
                    ]
                }
            ],
            temperature=0.1,
            max_completion_tokens=2000
        )
        
        content = response.choices[0].message.content
        return self._parse_json_response(content, "global context")
    
    def _analyze_positioned_crop(self, crop: Any, global_context: Dict[str, Any]) -> Dict[str, Any]:
        """
        Pass 2: Analyze a positioned crop for detailed component information.
        """
        # Convert crop image to base64
        crop_base64 = self._numpy_to_base64(crop.image)
        
        # Get relative position information
        rel_pos = {
            'relative_center_x': crop.global_center[0] / crop.global_width,
            'relative_center_y': crop.global_center[1] / crop.global_height,
            'relative_bounds': {
                'x': crop.crop_x / crop.global_width,
                'y': crop.crop_y / crop.global_height,
                'width': crop.crop_width / crop.global_width,
                'height': crop.crop_height / crop.global_height
            }
        }
        
        system_prompt = f"""You are an expert in analyzing engineering diagrams.

CRITICAL: You MUST always return valid JSON, even if the image is unclear or contains minimal content.

Analyze this cropped section from an engineering diagram. Look for:
1. Text labels (sizes, materials, component names)
2. Engineering components (valves, fittings, pipes, electrical, mechanical elements)  
3. Dimensional markings and specifications
4. Connection details and fitting descriptions
5. Any technical annotations or callouts

Even if you see very little, describe what IS visible and return the JSON structure.
        
        Return a JSON object with this structure:
        {{
            "crop_info": {{
                "global_position": {rel_pos},
                "region_type": "{crop.region_type}",
                "confidence": {crop.confidence}
            }},
            "detailed_components": [
                {{
                    "id": "unique_identifier",
                    "type": "pipe|fixture|connector|vent|valve|fitting|text_label",
                    "name": "descriptive_name_or_text_content",
                    "properties": {{
                        "material": "if_identifiable",
                        "diameter": "size_if_visible",
                        "text_content": "if_text_element",
                        "specifications": "detailed_specs_if_available"
                    }},
                    "local_position": {{"x": 0, "y": 0}},
                    "confidence": 0.8
                }}
            ],
            "local_relationships": [
                {{
                    "source_id": "component_id",
                    "target_id": "component_id",
                    "type": "CONNECTS_TO|ADJACENT|PART_OF",
                    "confidence": 0.8
                }}
            ],
            "text_elements": [
                {{
                    "content": "extracted_text",
                    "position": {{"x": 0, "y": 0}},
                    "type": "label|dimension|specification|identifier"
                }}
            ]
        }}
        
        Be extremely detailed and precise. Extract ALL visible text and component details."""
        
        user_prompt = "Analyze this engineering diagram crop. Extract any visible text, components, or technical details. ALWAYS return the complete JSON structure, even if you find nothing - use empty arrays for missing data."
        
        response = self.client.chat.completions.create(
            model="gpt-4o",  # Use GPT-4o for more reliable crop analysis
            messages=[
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": user_prompt},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{crop_base64}",
                                "detail": "high"  # High detail for crops
                            }
                        }
                    ]
                }
            ],
            temperature=0.0,
            max_completion_tokens=2000
        )
        
        content = response.choices[0].message.content
        return self._parse_json_response(content, f"crop analysis ({crop.region_type})")
    
    def _integrate_multi_pass_results(self, 
                                    global_context: Dict[str, Any],
                                    crop_analyses: List[Dict[str, Any]],
                                    positioned_crops: List[Any]) -> Dict[str, Any]:
        """
        Pass 3: Integrate global context with detailed crop analyses.
        """
        system_prompt = """You are an expert in analyzing engineering diagrams.

TASK: Combine multiple analysis results into a unified scene graph.

CRITICAL: You MUST return valid JSON with the complete structure.

You will receive:
1. Global diagram context
2. Systematic grid-based crop analyses with overlap and connection data
3. Grid adjacency information showing which crops are neighbors
4. Boundary connection points where lines cross between crops

Use the grid layout and detected connections to correlate components and relationships across crop boundaries.
        
        Return a JSON object with this structure:
        {
            "title": "comprehensive_diagram_description",
            "components": [
                {
                    "id": "unique_identifier",
                    "type": "pipe|fixture|connector|vent|valve|fitting",
                    "name": "descriptive_name",
                    "properties": {
                        "material": "material_if_known",
                        "diameter": "size_if_known",
                        "specifications": "detailed_specs"
                    },
                    "position": {"x": 0, "y": 0},
                    "dimensions": {"width": 0, "height": 0},
                    "source_analysis": "global|crop_N",
                    "confidence": 0.8
                }
            ],
            "relationships": [
                {
                    "source_id": "component_id",
                    "target_id": "component_id",
                    "type": "CONNECTS_TO|ABOVE|BELOW|CONTAINS|FLOWS_TO|SUPPORTS|PARALLEL_TO|ADJACENT",
                    "properties": {"distance": "if_measurable"},
                    "reasoning": "explanation_of_relationship",
                    "confidence": 0.8
                }
            ],
            "metadata": {
                "diagram_type": "from_global_context",
                "scale": "if_available",
                "analysis_method": "multi_pass_integration",
                "total_crops_analyzed": 0,
                "integration_notes": "any_conflicts_or_assumptions"
            }
        }
        
        Use spatial reasoning to determine relationships. Use the information presented in crop analysis plus 
        what you know about the crop relitive locations to intuit relationships that exist across crops. Items that show up
        in multiple crops should only be included in the scene graph once."""
        
        integration_data = {
            "global_context": global_context,
            "crop_analyses": crop_analyses,
            "crop_positions": [{
                "crop_index": i,
                "global_bounds": crop.global_bounds,
                "region_type": crop.region_type,
                "confidence": crop.confidence
            } for i, crop in enumerate(positioned_crops)]
        }
        
        # Compress the integration data to reduce token usage
        compressed_data = self._compress_integration_data(integration_data)
        compressed_json = json.dumps(compressed_data, separators=(',', ':'))
        
        logger.info(f"Integration context size: {len(compressed_json):,} characters")
        logger.info(f"Crops with data: {len([c for c in compressed_data.get('crop_analyses', []) if c.get('components_count', 0) > 0])}")
        
        user_prompt = f"Integrate these analyses into a scene graph:\n\n{compressed_json}"
        
        response = self.client.chat.completions.create(
            model="chatgpt-4o-latest",  # Use GPT-5 for final integration
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.0,
            # max_completion_tokens=2500
        )
        
        content = response.choices[0].message.content
        return self._parse_json_response(content, "integration analysis")
    
    def _numpy_to_base64(self, image) -> str:
        """Convert numpy array to base64 string with size optimization for GPT"""
        import cv2
        import numpy as np
        from PIL import Image
        import io
        
        # Convert to PIL Image for better size control
        if len(image.shape) == 3:
            pil_image = Image.fromarray(image.astype('uint8'), 'RGB')
        else:
            pil_image = Image.fromarray(image.astype('uint8'), 'L').convert('RGB')
        
        # Resize if too large for GPT API (keep under 1024x1024)
        max_size = (1024, 1024)
        if pil_image.size[0] > max_size[0] or pil_image.size[1] > max_size[1]:
            original_size = pil_image.size
            pil_image.thumbnail(max_size, Image.Resampling.LANCZOS)
            logger.info(f"Resized crop for GPT: {original_size} -> {pil_image.size}")
        
        # Convert to base64
        buffer = io.BytesIO()
        pil_image.save(buffer, format='PNG', optimize=True)
        return base64.b64encode(buffer.getvalue()).decode('utf-8')
    
    def _compress_integration_data(self, integration_data: Dict[str, Any]) -> Dict[str, Any]:
        """Compress integration data to reduce token usage while preserving essential info"""
        compressed = {}
        
        # Compress global context - keep only essential fields
        if 'global_context' in integration_data:
            gc = integration_data['global_context']
            compressed['global_context'] = {
                'diagram_type': gc.get('diagram_overview', {}).get('type', 'unknown'),
                'title': gc.get('diagram_overview', {}).get('title', 'Engineering Diagram'),
                'zones': len(gc.get('major_zones', [])),
                'flow_patterns': len(gc.get('global_flow_patterns', []))
            }
        
        # Compress crop analyses - summarize key findings
        if 'crop_analyses' in integration_data:
            compressed_crops = []
            for i, crop in enumerate(integration_data['crop_analyses']):
                crop_info = crop.get('crop_info', {})
                compressed_crop = {
                    'crop_id': i,
                    'grid_position': crop_info.get('grid_position', {}),
                    'adjacent_cells': crop_info.get('adjacent_cells', []),
                    'boundary_connections': len(crop_info.get('connection_points', [])),
                    'components_count': len(crop.get('detailed_components', [])),
                    'text_count': len(crop.get('text_elements', [])),
                    'overlap_ratio': crop_info.get('overlap_ratio', 0)
                }
                
                # Include top components and text if found
                components = crop.get('detailed_components', [])
                if components:
                    compressed_crop['top_components'] = [
                        {
                            'id': comp.get('id', f'comp_{j}'),
                            'type': comp.get('type', 'unknown'),
                            'name': comp.get('name', 'Unknown')[:50],  # Truncate long names
                            'material': comp.get('properties', {}).get('material', ''),
                            'size': comp.get('properties', {}).get('diameter', '')
                        } for j, comp in enumerate(components[:3])  # Max 3 components per crop
                    ]
                
                text_elements = crop.get('text_elements', [])
                if text_elements:
                    compressed_crop['key_text'] = [
                        text.get('content', '')[:30] for text in text_elements[:3]  # Max 3 text elements, truncated
                    ]
                
                compressed_crops.append(compressed_crop)
            
            compressed['crop_analyses'] = compressed_crops
        
        # Compress crop positions - keep only essential positioning
        if 'crop_positions' in integration_data:
            compressed['crop_positions'] = [
                {
                    'crop_id': pos['crop_index'],
                    'region_type': pos['region_type'],
                    'center_x': pos['global_bounds'][0] + pos['global_bounds'][2] // 2,
                    'center_y': pos['global_bounds'][1] + pos['global_bounds'][3] // 2
                } for pos in integration_data['crop_positions']
            ]
        
        return compressed
    
    def _parse_json_response(self, content: str, analysis_type: str) -> Dict[str, Any]:
        """Parse JSON response with error handling"""
        if not content or not content.strip():
            logger.warning(f"Empty response from {analysis_type}")
            # Return minimal valid structure for empty responses
            if "crop analysis" in analysis_type:
                return {
                    "crop_info": {"confidence": 0.1, "empty_response": True},
                    "detailed_components": [],
                    "local_relationships": [], 
                    "text_elements": []
                }
            else:
                return {
                    "components": [],
                    "relationships": [],
                    "metadata": {"empty_response": True}
                }
        
        try:
            # Try to extract JSON from markdown if present
            if "```json" in content.lower():
                json_start = content.lower().find("```json") + 7
                json_end = content.find("```", json_start)
                if json_end == -1:
                    json_content = content[json_start:].strip()
                else:
                    json_content = content[json_start:json_end].strip()
                return json.loads(json_content)
            elif "```" in content:
                json_start = content.find("```") + 3
                json_end = content.rfind("```")
                if json_end == -1 or json_end <= json_start:
                    json_content = content[json_start:].strip()
                else:
                    json_content = content[json_start:json_end].strip()
                return json.loads(json_content)
            else:
                return json.loads(content.strip())
                
        except json.JSONDecodeError as e:
            logger.warning(f"Failed to parse JSON from {analysis_type}: {e}")
            logger.warning(f"Content: {content[:200]}...")
            # Return minimal structure instead of failing
            return {
                "detailed_components": [],
                "local_relationships": [], 
                "text_elements": [],
                "crop_info": {"confidence": 0.1},
                "error": f"JSON parse error: {str(e)}"
            }
    
    def answer_question_with_graph_context(self, question: str, graph_data: Dict[str, Any]) -> Dict[str, Any]:
        """Answer questions about engineering diagrams using complete graph context"""
        
        system_prompt = """You are an expert engineer analyzing scene graphs from engineering diagrams.
        
        You will receive complete scene graph data including components and relationships.
        Analyze this data and answer questions about the engineering system.
        
        Provide detailed, technical answers that demonstrate understanding of:
        - System topology and connections
        - Material properties and specifications  
        - Spatial relationships and flow patterns
        - Potential failure modes and impacts
        
        Always explain your reasoning and cite specific components when relevant."""
        
        user_prompt = f"Question: {question}\n\nComplete Scene Graph Data:\n{json.dumps(graph_data, indent=2)}"
        
        try:
            response = self.client.chat.completions.create(
                model=self.gpt4o_mini_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.1,
                max_completion_tokens=2000
            )
            
            content = response.choices[0].message.content
            
            # Return simple response format
            return {
                "answer": content,
                "confidence": 0.9
            }
                
        except Exception as e:
            logger.error(f"Question answering failed: {e}")
            raise