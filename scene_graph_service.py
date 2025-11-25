import logging
import uuid
from typing import Optional, List, Dict, Any
from models import SceneGraph, SceneGraphNode, SceneGraphRelationship, ComponentType, RelationshipType
from openai_client import OpenAIClient
from document_processor import DocumentProcessor
from database import db

logger = logging.getLogger(__name__)

class SceneGraphService:
    def __init__(self, enable_multi_scale: bool = True):
        self.openai_client = OpenAIClient()
        self.doc_processor = DocumentProcessor(enable_multi_scale=enable_multi_scale)
        self.multi_scale_integrator = None
        if enable_multi_scale:
            from multi_scale_integrator import MultiScaleIntegrator
            self.multi_scale_integrator = MultiScaleIntegrator()
        self.enable_multi_scale = enable_multi_scale
    
    def create_scene_graph_from_file(self, filename: str, file_bytes: bytes) -> SceneGraph:
        try:
            # Process the file with multi-scale analysis
            image_b64, text_content, positioned_crops = self.doc_processor.process_file(filename, file_bytes)
            
            # Intelligent analysis method selection based on image characteristics
            scene_data = self._select_optimal_analysis_method(
                image_b64, text_content, positioned_crops, filename
            )
            
            # Convert to SceneGraph model
            scene_graph = self._convert_to_scene_graph(scene_data, filename)
            
            # Store in Neo4j
            success = db.store_scene_graph(scene_graph)
            if not success:
                raise Exception("Failed to store scene graph in database")
            
            logger.info(f"Scene graph created for {filename}: {len(scene_graph.nodes)} nodes, {len(scene_graph.relationships)} relationships")
            
            return scene_graph
            
        except Exception as e:
            logger.error(f"Failed to create scene graph: {e}")
            raise
    
    def _convert_to_scene_graph(self, scene_data: Dict[str, Any], filename: str) -> SceneGraph:
        diagram_id = str(uuid.uuid4())
        
        # Convert components to nodes
        nodes = []
        for comp_data in scene_data.get('components', []):
            try:
                node = SceneGraphNode(
                    id=comp_data.get('id', str(uuid.uuid4())),
                    type=ComponentType(comp_data.get('type', 'pipe')),
                    name=comp_data.get('name', 'Unknown'),
                    properties=comp_data.get('properties', {}),
                    position=comp_data.get('position'),
                    dimensions=comp_data.get('dimensions')
                )
                nodes.append(node)
            except Exception as e:
                logger.warning(f"Skipping invalid component: {e}")
                continue
        
        # Convert relationships
        relationships = []
        for rel_data in scene_data.get('relationships', []):
            try:
                relationship = SceneGraphRelationship(
                    source_id=rel_data.get('source_id'),
                    target_id=rel_data.get('target_id'),
                    type=RelationshipType(rel_data.get('type', 'CONNECTS_TO')),
                    properties=rel_data.get('properties')
                )
                relationships.append(relationship)
            except Exception as e:
                logger.warning(f"Skipping invalid relationship: {e}")
                continue
        
        # Create metadata
        metadata = scene_data.get('metadata', {})
        metadata['source_filename'] = filename
        metadata['processing_timestamp'] = str(uuid.uuid4())  # Use as timestamp placeholder
        
        scene_graph = SceneGraph(
            diagram_id=diagram_id,
            title=scene_data.get('title', f"Diagram from {filename}"),
            nodes=nodes,
            relationships=relationships,
            metadata=metadata
        )
        
        return scene_graph
    
    def _analyze_with_multi_scale(self, 
                                image_b64: str, 
                                text_content: Optional[str],
                                positioned_crops: List[Any],
                                filename: str) -> Dict[str, Any]:
        """Perform multi-scale analysis using the new pipeline"""
        try:
            import numpy as np
            from PIL import Image
            import base64
            import io
            
            # Convert base64 to numpy array for integration
            image_data = base64.b64decode(image_b64)
            pil_image = Image.open(io.BytesIO(image_data))
            image_np = np.array(pil_image)
            
            # Multi-pass OpenAI analysis
            openai_result = self.openai_client.analyze_diagram_multi_pass(
                image_b64, positioned_crops, text_content
            )
            
            # If we have the multi-scale integrator, use it for final integration
            if self.multi_scale_integrator:
                logger.info("Performing advanced multi-scale integration")
                
                # Extract components from positioned crops for integration
                # Note: This would require more detailed implementation based on 
                # how the crop analyses are structured
                
                # For now, return the OpenAI multi-pass result
                # In a full implementation, we would:
                # 1. Extract global context from openai_result
                # 2. Extract individual crop analyses 
                # 3. Run integrator.integrate_analyses()
                
                integrated_result = openai_result
                
                # Add multi-scale metadata
                if 'metadata' not in integrated_result:
                    integrated_result['metadata'] = {}
                
                integrated_result['metadata'].update({
                    'multi_scale_enabled': True,
                    'total_crops_analyzed': len(positioned_crops),
                    'crop_summary': self.doc_processor.get_crop_summary(positioned_crops)
                })
                
                return integrated_result
            else:
                return openai_result
                
        except Exception as e:
            logger.error(f"Multi-scale analysis failed: {e}")
            logger.info("Falling back to single-scale analysis")
            return self.openai_client.analyze_diagram_with_gpt5(image_b64, text_content)
    
    def _select_optimal_analysis_method(self, 
                                      image_b64: str, 
                                      text_content: Optional[str],
                                      positioned_crops: List[Any],
                                      filename: str) -> Dict[str, Any]:
        """Intelligently select the best analysis method based on image characteristics"""
        
        # Determine image size from base64 (approximate)
        estimated_size = len(image_b64) * 0.75  # Rough estimate of decoded size
        
        # Decision logic based on successful test_gpt_suggested.py insights
        if estimated_size < 50000:  # Small images (like SimpleRiser.png ~27KB)
            logger.info(f"Small image detected (~{estimated_size/1000:.0f}KB) - using simple single-image analysis")
            return self.openai_client.analyze_diagram_simple(image_b64, text_content)
            
        elif estimated_size < 200000:  # Medium images 
            logger.info(f"Medium image detected (~{estimated_size/1000:.0f}KB) - using simple single-image analysis")
            return self.openai_client.analyze_diagram_simple(image_b64, text_content)
            
        elif self.enable_multi_scale and positioned_crops:
            # Large images - use tiling only when necessary
            logger.info(f"Large image detected (~{estimated_size/1000:.0f}KB) - using multi-scale tiling with {len(positioned_crops)} tiles")
            return self._analyze_with_multi_scale(
                image_b64, text_content, positioned_crops, filename
            )
        else:
            # Fallback to original method
            logger.info("Using fallback single-scale analysis")
            return self.openai_client.analyze_diagram_with_gpt5(image_b64, text_content)
    
    def query_scene_graphs(self, question: str, diagram_id: Optional[str] = None) -> Dict[str, Any]:
        try:
            # Get the complete scene graph data
            if diagram_id:
                graph_data = self._get_complete_scene_graph(diagram_id)
            else:
                # If no specific diagram, get the most recent one
                diagrams = db.get_all_diagrams()
                if not diagrams:
                    raise ValueError("No diagrams found in database")
                diagram_id = diagrams[0]['diagram_id']
                graph_data = self._get_complete_scene_graph(diagram_id)
            
            if not graph_data:
                raise ValueError(f"No data found for diagram {diagram_id}")
            
            # Use GPT to analyze the graph and answer the question
            response = self.openai_client.answer_question_with_graph_context(question, graph_data)
            
            logger.info(f"Question answered using full graph context")
            return response
            
        except Exception as e:
            logger.error(f"Query processing failed: {e}")
            raise
    
    def _get_complete_scene_graph(self, diagram_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve the complete scene graph data for a diagram"""
        try:
            # Get diagram info
            diagram_info = db.get_diagram_info(diagram_id)
            if not diagram_info:
                return None
            
            # Get all components
            components = db.execute_cypher("""
                MATCH (d:Diagram {id: $diagram_id})-[:CONTAINS]->(c:Component)
                RETURN c.id as id, c.type as type, c.name as name,
                       c.material as material, c.diameter as diameter, 
                       c.length as length, c.flow_direction as flow_direction,
                       c.position_x as position_x, c.position_y as position_y,
                       c.width as width, c.height as height
            """, {'diagram_id': diagram_id})
            
            # Get all relationships
            relationships = db.execute_cypher("""
                MATCH (d:Diagram {id: $diagram_id})-[:CONTAINS]->(c1:Component)
                MATCH (d)-[:CONTAINS]->(c2:Component)
                MATCH (c1)-[r]->(c2)
                WHERE type(r) IN ['CONNECTS_TO', 'FLOWS_TO', 'ABOVE', 'BELOW', 'PARALLEL_TO', 'SUPPORTS', 'CONTAINS']
                RETURN c1.id as source_id, c2.id as target_id, type(r) as relationship_type,
                       r.distance as distance, r.angle as angle
            """, {'diagram_id': diagram_id})
            
            # Structure the data
            graph_data = {
                'diagram': {
                    'id': diagram_id,
                    'title': diagram_info.get('title', 'Unknown'),
                    'diagram_type': diagram_info.get('diagram_type', ''),
                    'source_filename': diagram_info.get('source_filename', ''),
                    'building_zone': diagram_info.get('building_zone', ''),
                    'floor_level': diagram_info.get('floor_level', ''),
                    'scale': diagram_info.get('scale', '')
                },
                'components': components,
                'relationships': relationships,
                'summary': {
                    'total_components': len(components),
                    'total_relationships': len(relationships)
                }
            }
            
            return graph_data
            
        except Exception as e:
            logger.error(f"Failed to get complete scene graph: {e}")
            return None
    
    
    def get_diagram_summary(self, diagram_id: str) -> Optional[Dict[str, Any]]:
        try:
            info = db.get_diagram_info(diagram_id)
            if not info:
                return None
            
            # Get sample components
            sample_components = db.execute_cypher("""
                MATCH (d:Diagram {id: $diagram_id})-[:CONTAINS]->(c:Component)
                RETURN c.name as name, c.type as type, c.properties as properties
                LIMIT 5
            """, {'diagram_id': diagram_id})
            
            info['sample_components'] = sample_components
            return info
            
        except Exception as e:
            logger.error(f"Failed to get diagram summary: {e}")
            return None
    
    def list_all_diagrams(self) -> List[Dict[str, Any]]:
        try:
            return db.get_all_diagrams()
        except Exception as e:
            logger.error(f"Failed to list diagrams: {e}")
            return []
    
    def get_processing_info(self, filename: str, file_bytes: bytes) -> Dict[str, Any]:
        """Get information about how a file would be processed without actually processing it"""
        try:
            # Quick validation and region detection
            self.doc_processor.validate_file(filename, len(file_bytes))
            
            if not self.enable_multi_scale:
                return {
                    'analysis_method': 'single_scale',
                    'multi_scale_enabled': False
                }
            
            # Process for region detection only
            image_b64, _, positioned_crops = self.doc_processor.process_file(filename, file_bytes)
            
            if positioned_crops:
                crop_summary = self.doc_processor.get_crop_summary(positioned_crops)
                return {
                    'analysis_method': 'multi_scale',
                    'multi_scale_enabled': True,
                    'crop_info': crop_summary,
                    'estimated_processing_time': 'high',
                    'expected_quality': 'enhanced'
                }
            else:
                return {
                    'analysis_method': 'single_scale',
                    'multi_scale_enabled': True,
                    'reason': 'no_regions_detected',
                    'estimated_processing_time': 'medium',
                    'expected_quality': 'standard'
                }
                
        except Exception as e:
            logger.error(f"Failed to get processing info: {e}")
            return {
                'analysis_method': 'unknown',
                'error': str(e)
            }
    
    def create_scene_graph_legacy(self, filename: str, file_bytes: bytes) -> SceneGraph:
        """Legacy interface that forces single-scale analysis for backward compatibility"""
        original_multi_scale = self.enable_multi_scale
        try:
            # Temporarily disable multi-scale
            self.enable_multi_scale = False
            self.doc_processor.enable_multi_scale = False
            
            return self.create_scene_graph_from_file(filename, file_bytes)
        finally:
            # Restore original settings
            self.enable_multi_scale = original_multi_scale
            self.doc_processor.enable_multi_scale = original_multi_scale