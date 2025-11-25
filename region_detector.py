import cv2
import numpy as np
import logging
from typing import List, Dict, Tuple, Any
from dataclasses import dataclass

logger = logging.getLogger(__name__)

@dataclass
class DetectedRegion:
    """Represents a detected region of interest in an image"""
    x: int
    y: int
    width: int
    height: int
    confidence: float
    region_type: str  # 'text_dense', 'component_cluster', 'structural'
    metadata: Dict[str, Any]

class RegionDetector:
    """
    Detects regions of interest in engineering diagrams for enhanced OCR and analysis.
    Focus on identifying areas without making relationship assumptions.
    """
    
    def __init__(self, min_region_size: int = 50, max_regions: int = 12, tile_size: int = 1024, overlap_ratio: float = 0.25):
        self.min_region_size = min_region_size
        self.max_regions = max_regions
        self.tile_size = tile_size
        self.overlap_ratio = overlap_ratio
        
    def detect_regions(self, image: np.ndarray, use_llm_planning: bool = True) -> List[DetectedRegion]:
        """
        Main method to detect all types of regions in the image.
        
        Args:
            image: Input image as numpy array (RGB or BGR)
            use_llm_planning: Whether to use LLM for intelligent crop planning
            
        Returns:
            List of detected regions sorted by confidence
        """
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
        else:
            gray = image.copy()
            
        # Try LLM-directed cropping first
        if use_llm_planning:
            try:
                llm_regions = self._plan_intelligent_crops(image)
                if llm_regions and len(llm_regions) >= 3:
                    logger.info(f"Using LLM-planned regions: {len(llm_regions)}")
                    return llm_regions
                else:
                    logger.info("LLM planning returned insufficient regions, falling back to computer vision")
            except Exception as e:
                logger.warning(f"LLM crop planning failed: {e}, falling back to computer vision")
        
        # Use simple 512x512 tiling with overlap - universal approach
        regions = self._create_overlapping_tiles(gray)
        
        logger.info(f"Created {len(regions)} overlapping tiles")
        return regions
    
    def _detect_text_dense_regions(self, gray: np.ndarray) -> List[DetectedRegion]:
        """Detect areas with high text density optimized for engineering diagrams"""
        regions = []
        
        # Enhanced text detection for engineering diagrams
        # Use adaptive thresholding - better for varying contrast in diagrams
        adaptive_thresh = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 15, 2
        )
        
        # Morphological operations to connect text characters and find text blocks
        text_kernel_h = cv2.getStructuringElement(cv2.MORPH_RECT, (10, 1))  # Horizontal text connection
        text_kernel_v = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 3))   # Vertical text connection
        
        # Connect horizontally to form words/lines
        h_morph = cv2.morphologyEx(adaptive_thresh, cv2.MORPH_CLOSE, text_kernel_h)
        # Connect vertically to form text blocks
        text_morph = cv2.morphologyEx(h_morph, cv2.MORPH_CLOSE, text_kernel_v)
        
        # Find contours
        contours, _ = cv2.findContours(text_morph, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        text_boxes = []
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            area = w * h
            aspect_ratio = w / h if h > 0 else 0
            
            # Engineering diagram text characteristics:
            # - Title blocks: large rectangular areas with text
            # - Labels: smaller text near components  
            # - Specifications: medium-sized text blocks
            if (area > 200 and  # Larger minimum for meaningful text blocks
                0.2 < aspect_ratio < 20 and  # Wider range for title blocks
                h > 10 and h < 150 and  # Text height range
                w > 20):  # Minimum width for readable text
                
                # Additional filtering for diagram-specific text
                text_density = self._calculate_text_density(gray[y:y+h, x:x+w])
                if text_density > 0.05:  # Has sufficient text content
                    text_boxes.append((x, y, w, h))
        
        # Look for title blocks specifically (right side typically)
        title_blocks = self._find_title_blocks(gray)
        text_boxes.extend(title_blocks)
        
        # Look for component label clusters
        label_clusters = self._find_label_clusters(gray)
        text_boxes.extend(label_clusters)
        
        # Merge nearby text boxes with larger merge distance for diagrams
        merged_regions = self._merge_nearby_boxes(text_boxes, merge_distance=80)
        
        for x, y, w, h in merged_regions:
            if w * h >= self.min_region_size:
                roi = gray[y:y+h, x:x+w]
                confidence = self._calculate_text_density_confidence(roi)
                
                regions.append(DetectedRegion(
                    x=x, y=y, width=w, height=h,
                    confidence=confidence,
                    region_type='text_dense',
                    metadata={'text_box_count': len([box for box in text_boxes if self._box_overlap((x,y,w,h), box) > 0.3])}
                ))
        
        return regions
    
    def _detect_component_clusters(self, gray: np.ndarray) -> List[DetectedRegion]:
        """Detect individual riser systems and component areas for detailed analysis"""
        regions = []
        h, w = gray.shape
        
        # Method 1: Detect individual riser systems using vertical line detection
        # Engineering diagrams have vertical main stacks with horizontal branches
        
        # Detect vertical lines (main stacks)
        vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 30))
        vertical_lines = cv2.morphologyEx(gray, cv2.MORPH_OPEN, vertical_kernel)
        
        # Detect horizontal lines (branches)  
        horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (20, 1))
        horizontal_lines = cv2.morphologyEx(gray, cv2.MORPH_OPEN, horizontal_kernel)
        
        # Combine to find intersection areas (where risers connect)
        combined_lines = cv2.add(vertical_lines, horizontal_lines)
        
        # Find contours of line intersections
        contours, _ = cv2.findContours(combined_lines, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        riser_centers = []
        for contour in contours:
            x, y, w_line, h_line = cv2.boundingRect(contour)
            area = w_line * h_line
            
            # Look for significant line intersections that indicate riser systems
            if area > 500 and max(w_line, h_line) > 50:
                center_x = x + w_line // 2
                center_y = y + h_line // 2
                riser_centers.append((center_x, center_y))
        
        # Method 2: Create analysis regions around each detected riser center
        riser_regions = []
        for center_x, center_y in riser_centers:
            # Create a region around each riser center
            region_size = 400  # 400x400 pixel regions around riser centers
            
            region_x = max(0, center_x - region_size // 2)
            region_y = max(0, center_y - region_size // 2)
            region_w = min(w - region_x, region_size)
            region_h = min(h - region_y, region_size)
            
            if region_w > 200 and region_h > 200:  # Ensure reasonable size
                riser_regions.append((region_x, region_y, region_w, region_h))
        
        # Always use overlapping grid for systematic, reliable coverage
        regions.extend(self._create_overlapping_grid(gray))
        
        return regions
    
    def _detect_structural_elements(self, gray: np.ndarray) -> List[DetectedRegion]:
        """Detect structural elements like floor lines, boundaries, zones"""
        regions = []
        
        # Detect horizontal and vertical lines (potential floor/zone boundaries)
        horizontal_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (25, 1))
        vertical_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (1, 25))
        
        horizontal_lines = cv2.morphologyEx(gray, cv2.MORPH_OPEN, horizontal_kernel)
        vertical_lines = cv2.morphologyEx(gray, cv2.MORPH_OPEN, vertical_kernel)
        
        # Combine line detections
        lines = cv2.add(horizontal_lines, vertical_lines)
        
        # Find contours of structural elements
        contours, _ = cv2.findContours(lines, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            
            # Look for long thin structures (lines) or significant rectangular areas
            aspect_ratio = w / h if h > 0 else float('inf')
            is_line = aspect_ratio > 5 or aspect_ratio < 0.2
            is_large_area = w * h > gray.shape[0] * gray.shape[1] * 0.1
            
            if (is_line and max(w, h) > 100) or is_large_area:
                # Expand region around structural element for context
                margin = 20
                x = max(0, x - margin)
                y = max(0, y - margin)
                w = min(gray.shape[1] - x, w + 2 * margin)
                h = min(gray.shape[0] - y, h + 2 * margin)
                
                confidence = 0.6  # Medium confidence for structural elements
                
                regions.append(DetectedRegion(
                    x=x, y=y, width=w, height=h,
                    confidence=confidence,
                    region_type='structural',
                    metadata={'aspect_ratio': aspect_ratio, 'is_line': is_line}
                ))
        
        return regions
    
    def _merge_nearby_boxes(self, boxes: List[Tuple[int, int, int, int]], merge_distance: int) -> List[Tuple[int, int, int, int]]:
        """Merge boxes that are close to each other"""
        if not boxes:
            return []
        
        merged = []
        used = set()
        
        for i, box1 in enumerate(boxes):
            if i in used:
                continue
                
            group = [box1]
            used.add(i)
            
            for j, box2 in enumerate(boxes[i+1:], i+1):
                if j in used:
                    continue
                    
                if self._boxes_nearby(box1, box2, merge_distance):
                    group.append(box2)
                    used.add(j)
            
            # Merge all boxes in group
            if len(group) == 1:
                merged.append(group[0])
            else:
                xs = [box[0] for box in group]
                ys = [box[1] for box in group]
                x_ends = [box[0] + box[2] for box in group]
                y_ends = [box[1] + box[3] for box in group]
                
                x = min(xs)
                y = min(ys)
                w = max(x_ends) - x
                h = max(y_ends) - y
                
                merged.append((x, y, w, h))
        
        return merged
    
    def _find_component_clusters(self, boxes: List[Tuple[int, int, int, int]], cluster_distance: int) -> List[List[Tuple[int, int, int, int]]]:
        """Find clusters of nearby component boxes"""
        if not boxes:
            return []
        
        clusters = []
        used = set()
        
        for i, box in enumerate(boxes):
            if i in used:
                continue
                
            cluster = [box]
            used.add(i)
            
            # Find all boxes connected to this cluster
            changed = True
            while changed:
                changed = False
                for j, other_box in enumerate(boxes):
                    if j in used:
                        continue
                        
                    # Check if this box is close to any box in the cluster
                    for cluster_box in cluster:
                        if self._boxes_nearby(cluster_box, other_box, cluster_distance):
                            cluster.append(other_box)
                            used.add(j)
                            changed = True
                            break
            
            if len(cluster) >= 2:  # Only keep clusters with multiple components
                clusters.append(cluster)
        
        return clusters
    
    def _boxes_nearby(self, box1: Tuple[int, int, int, int], box2: Tuple[int, int, int, int], distance: int) -> bool:
        """Check if two boxes are within distance of each other"""
        x1, y1, w1, h1 = box1
        x2, y2, w2, h2 = box2
        
        center1 = (x1 + w1//2, y1 + h1//2)
        center2 = (x2 + w2//2, y2 + h2//2)
        
        dist = np.sqrt((center1[0] - center2[0])**2 + (center1[1] - center2[1])**2)
        return dist <= distance
    
    def _box_overlap(self, box1: Tuple[int, int, int, int], box2: Tuple[int, int, int, int]) -> float:
        """Calculate overlap ratio between two boxes"""
        x1, y1, w1, h1 = box1
        x2, y2, w2, h2 = box2
        
        # Calculate intersection
        x_left = max(x1, x2)
        y_top = max(y1, y2)
        x_right = min(x1 + w1, x2 + w2)
        y_bottom = min(y1 + h1, y2 + h2)
        
        if x_right <= x_left or y_bottom <= y_top:
            return 0.0
        
        intersection = (x_right - x_left) * (y_bottom - y_top)
        union = w1 * h1 + w2 * h2 - intersection
        
        return intersection / union if union > 0 else 0.0
    
    def _calculate_text_density(self, roi: np.ndarray) -> float:
        """Calculate text density for engineering diagrams"""
        if roi.size == 0:
            return 0.0
        
        # Use edge detection to identify text-like features
        edges = cv2.Canny(roi, 50, 150)
        edge_density = np.sum(edges > 0) / edges.size
        return edge_density
    
    def _find_title_blocks(self, gray: np.ndarray) -> List[tuple]:
        """Find title blocks typically located on right side of engineering diagrams"""
        title_blocks = []
        h, w = gray.shape
        
        # Focus on right portion where title blocks are typically located
        right_region = gray[:, int(w * 0.7):]  # Right 30% of image
        
        # Look for rectangular regions with high text density
        adaptive_thresh = cv2.adaptiveThreshold(
            right_region, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
        )
        
        # Find rectangular contours that could be title blocks
        contours, _ = cv2.findContours(adaptive_thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        for contour in contours:
            x, y, w_block, h_block = cv2.boundingRect(contour)
            area = w_block * h_block
            
            # Title blocks are typically rectangular and substantial
            if (area > 5000 and  # Large enough to be a title block
                w_block > 100 and h_block > 50):  # Reasonable dimensions
                # Adjust x coordinate back to full image
                title_blocks.append((x + int(w * 0.7), y, w_block, h_block))
        
        return title_blocks
    
    def _find_label_clusters(self, gray: np.ndarray) -> List[tuple]:
        """Find clusters of labels near diagram components"""
        label_clusters = []
        h, w = gray.shape
        
        # Use smaller kernels to detect individual labels
        adaptive_thresh = cv2.adaptiveThreshold(
            gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 7, 2
        )
        
        # Small morphological operations for labels
        label_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 1))
        label_morph = cv2.morphologyEx(adaptive_thresh, cv2.MORPH_CLOSE, label_kernel)
        
        contours, _ = cv2.findContours(label_morph, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        small_text_boxes = []
        for contour in contours:
            x, y, w_label, h_label = cv2.boundingRect(contour)
            area = w_label * h_label
            
            # Look for small text labels (component names, dimensions, etc.)
            if (50 < area < 2000 and  # Small to medium text
                w_label > 10 and h_label > 6 and  # Readable size
                h_label < 50):  # Not too tall
                small_text_boxes.append((x, y, w_label, h_label))
        
        # Group small labels into clusters
        clusters = self._find_component_clusters(small_text_boxes, cluster_distance=150)
        
        for cluster in clusters:
            if len(cluster) >= 2:  # At least 2 labels to be interesting
                # Calculate bounding box for cluster
                xs = [box[0] for box in cluster]
                ys = [box[1] for box in cluster] 
                x_ends = [box[0] + box[2] for box in cluster]
                y_ends = [box[1] + box[3] for box in cluster]
                
                x = min(xs)
                y = min(ys)
                w_cluster = max(x_ends) - x
                h_cluster = max(y_ends) - y
                
                label_clusters.append((x, y, w_cluster, h_cluster))
        
        return label_clusters
    
    def _calculate_text_density_confidence(self, roi: np.ndarray) -> float:
        """Calculate confidence score based on text density in region"""
        if roi.size == 0:
            return 0.0
        
        # Enhanced confidence calculation for engineering diagrams
        # Use multiple indicators
        
        # 1. Edge density (indicates text/line complexity)
        edges = cv2.Canny(roi, 30, 100)
        edge_density = np.sum(edges > 0) / edges.size
        
        # 2. Variance (indicates contrast/detail)
        variance = np.var(roi) / (255 * 255)  # Normalize
        
        # 3. Text-like pattern detection
        adaptive_thresh = cv2.adaptiveThreshold(
            roi, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
        )
        text_pattern = np.sum(adaptive_thresh == 0) / adaptive_thresh.size
        
        # Combine indicators with weights optimized for engineering diagrams
        confidence = (
            edge_density * 0.4 +      # Edge complexity
            variance * 0.3 +          # Detail/contrast
            text_pattern * 0.3        # Text pattern strength
        )
        
        return min(1.0, confidence * 2)  # Scale up and cap at 1.0
    
    def _calculate_content_density(self, roi: np.ndarray) -> float:
        """Calculate content density for grid-based detection"""
        if roi.size == 0:
            return 0.0
        
        # Use edge detection to measure diagram content
        edges = cv2.Canny(roi, 30, 100)
        content_density = np.sum(edges > 0) / edges.size
        return min(1.0, content_density * 5)  # Scale for sensitivity
    
    def _calculate_component_confidence(self, roi: np.ndarray) -> float:
        """Calculate confidence for component regions"""
        if roi.size == 0:
            return 0.0
        
        # Look for component-like features: lines, text, connections
        edges = cv2.Canny(roi, 50, 150)
        edge_density = np.sum(edges > 0) / edges.size
        
        # Look for text patterns
        adaptive_thresh = cv2.adaptiveThreshold(
            roi, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
        )
        text_density = np.sum(adaptive_thresh == 0) / adaptive_thresh.size
        
        # Combine indicators
        confidence = edge_density * 0.6 + text_density * 0.4
        return min(1.0, confidence * 3)
    
    def _remove_overlaps(self, regions: List[DetectedRegion], overlap_threshold: float = 0.5) -> List[DetectedRegion]:
        """Remove regions that significantly overlap, keeping the higher confidence one"""
        if len(regions) <= 1:
            return regions
        
        # Sort by confidence descending
        sorted_regions = sorted(regions, key=lambda r: r.confidence, reverse=True)
        
        filtered = []
        for region in sorted_regions:
            keep = True
            for existing in filtered:
                overlap = self._box_overlap(
                    (region.x, region.y, region.width, region.height),
                    (existing.x, existing.y, existing.width, existing.height)
                )
                if overlap > overlap_threshold:
                    keep = False
                    break
            
            if keep:
                filtered.append(region)
        
        return filtered
    
    def _plan_intelligent_crops(self, image: np.ndarray) -> List[DetectedRegion]:
        """Use LLM to intelligently plan crop regions based on engineering diagram content"""
        try:
            from openai import OpenAI
            import base64
            import io
            from PIL import Image
            import json
            import os
            
            # Convert to low-res image for planning (save tokens/cost)
            if len(image.shape) == 3:
                pil_image = Image.fromarray(image.astype('uint8'), 'RGB')
            else:
                pil_image = Image.fromarray(image.astype('uint8'), 'L').convert('RGB')
            
            # Resize to small size for planning
            planning_size = (512, 512)
            pil_image.thumbnail(planning_size, Image.Resampling.LANCZOS)
            
            # Convert to base64
            buffer = io.BytesIO()
            pil_image.save(buffer, format='PNG', optimize=True)
            image_b64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
            
            # Get API client
            from config import Config
            client = OpenAI(
                api_key=Config.OPENAI_API_KEY,
                base_url="https://api.openai.com/v1"
            )
            
            # Calculate scale factor for coordinate conversion
            original_h, original_w = image.shape[:2]
            scale_x = original_w / pil_image.size[0]
            scale_y = original_h / pil_image.size[1]
            
            system_prompt = f"""You are an expert in analyzing engineering diagrams for optimal cropping strategy.

TASK: Plan intelligent crop regions for detailed analysis of this engineering diagram.

GOALS:
1. Identify natural system boundaries (don't split related components)
2. Ensure crops capture complete subsystems with their connections
3. Include overlaps where systems connect
4. Prioritize areas with text, specifications, and component details

CROP REQUIREMENTS:
- 6-10 regions total
- Size: 200-400 pixels each (in this {pil_image.size[0]}×{pil_image.size[1]} image)
- Include 10-15% overlap between adjacent regions
- Avoid cutting through obvious connection lines

Return JSON with this structure:
{{
    "crop_strategy": {{
        "reasoning": "overall_strategy_explanation",
        "diagram_type": "detected_type",
        "focus_areas": ["list", "of", "key", "areas"]
    }},
    "crops": [
        {{
            "id": "crop_1",
            "purpose": "what_this_crop_analyzes",
            "x": 0,
            "y": 0, 
            "width": 300,
            "height": 300,
            "priority": "high|medium|low",
            "expected_content": "description_of_expected_content",
            "overlap_with": ["crop_2", "crop_3"],
            "connection_points": ["description_of_boundary_connections"]
        }}
    ]
}}"""
            
            user_prompt = "Analyze this engineering diagram and plan optimal crop regions for detailed analysis. Focus on preserving system relationships and connections."
            
            response = client.chat.completions.create(
                model=Config.GPT4O_MINI_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": user_prompt},
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url": f"data:image/png;base64,{image_b64}",
                                    "detail": "low"
                                }
                            }
                        ]
                    }
                ],
                temperature=0.1,
                max_completion_tokens=1500
            )
            
            content = response.choices[0].message.content
            if not content or not content.strip():
                logger.warning("Empty response from LLM crop planning")
                return []
            
            # Parse the crop plan
            crop_plan = self._parse_crop_plan(content, scale_x, scale_y)
            logger.info(f"LLM planned {len(crop_plan)} intelligent crop regions")
            
            return crop_plan
            
        except Exception as e:
            logger.error(f"LLM crop planning failed: {e}")
            return []
    
    def _parse_crop_plan(self, content: str, scale_x: float, scale_y: float) -> List[DetectedRegion]:
        """Parse LLM crop planning response and convert to DetectedRegion objects"""
        try:
            import json
            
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
            
            crop_data = json.loads(json_content)
            
            regions = []
            crops = crop_data.get('crops', [])
            
            for crop in crops:
                # Scale coordinates back to original image size
                x = int(crop.get('x', 0) * scale_x)
                y = int(crop.get('y', 0) * scale_y)
                width = int(crop.get('width', 100) * scale_x)
                height = int(crop.get('height', 100) * scale_y)
                
                # Determine region type based on purpose
                purpose = crop.get('purpose', '').lower()
                if 'text' in purpose or 'label' in purpose or 'title' in purpose:
                    region_type = 'text_dense'
                elif 'component' in purpose or 'system' in purpose:
                    region_type = 'component_cluster'
                else:
                    region_type = 'structural'
                
                # Set confidence based on priority
                priority = crop.get('priority', 'medium').lower()
                if priority == 'high':
                    confidence = 0.9
                elif priority == 'medium':
                    confidence = 0.7
                else:
                    confidence = 0.5
                
                region = DetectedRegion(
                    x=x, y=y, width=width, height=height,
                    confidence=confidence,
                    region_type=region_type,
                    metadata={
                        'llm_planned': True,
                        'purpose': crop.get('purpose', ''),
                        'expected_content': crop.get('expected_content', ''),
                        'overlap_with': crop.get('overlap_with', []),
                        'connection_points': crop.get('connection_points', []),
                        'crop_id': crop.get('id', f'llm_crop_{len(regions)}')
                    }
                )
                regions.append(region)
            
            # Sort by confidence and limit
            regions = sorted(regions, key=lambda r: r.confidence, reverse=True)
            regions = regions[:self.max_regions]
            
            logger.info(f"Parsed {len(regions)} LLM-planned regions")
            return regions
            
        except Exception as e:
            logger.error(f"Failed to parse LLM crop plan: {e}")
            return []
    
    def _create_overlapping_grid(self, gray: np.ndarray) -> List[DetectedRegion]:
        """Create systematic overlapping grid for reliable engineering diagram coverage"""
        regions = []
        h, w = gray.shape
        
        # Configure grid for engineering diagrams
        main_area_w = int(w * 0.75)  # Exclude right 25% (title block area)
        overlap_ratio = 0.15  # 15% overlap between adjacent cells
        
        # Calculate optimal grid size (aim for 6-9 regions)
        cols = 3  # Good balance for typical engineering diagram aspect ratios
        rows = 2
        
        # Calculate base cell size
        base_cell_w = main_area_w // cols
        base_cell_h = h // rows
        
        # Calculate actual cell size with overlap
        cell_w = int(base_cell_w * (1 + overlap_ratio))
        cell_h = int(base_cell_h * (1 + overlap_ratio))
        
        # Calculate step size (distance between cell starts)
        step_w = int(base_cell_w * (1 - overlap_ratio))
        step_h = int(base_cell_h * (1 - overlap_ratio))
        
        logger.info(f"Creating {rows}x{cols} overlapping grid with {overlap_ratio:.0%} overlap")
        
        for row in range(rows):
            for col in range(cols):
                # Calculate grid position
                grid_x = col * step_w
                grid_y = row * step_h
                
                # Ensure we don't exceed image boundaries
                actual_w = min(cell_w, main_area_w - grid_x)
                actual_h = min(cell_h, h - grid_y)
                
                if actual_w > 200 and actual_h > 200:  # Ensure meaningful size
                    # Check content density in this region
                    roi = gray[grid_y:grid_y+actual_h, grid_x:grid_x+actual_w]
                    content_density = self._calculate_content_density(roi)
                    
                    if content_density > 0.08:  # Has sufficient engineering content
                        # Calculate overlap information
                        overlap_info = self._calculate_grid_overlaps(
                            row, col, rows, cols, overlap_ratio
                        )
                        
                        # Detect connection points at boundaries
                        connection_points = self._detect_boundary_connections(
                            roi, grid_x, grid_y, actual_w, actual_h, gray
                        )
                        
                        region = DetectedRegion(
                            x=grid_x, y=grid_y, width=actual_w, height=actual_h,
                            confidence=content_density,
                            region_type='component_cluster',
                            metadata={
                                'grid_position': {'row': row, 'col': col},
                                'overlap_ratio': overlap_ratio,
                                'adjacent_cells': overlap_info['adjacent_cells'],
                                'connection_points': connection_points,
                                'content_density': content_density,
                                'grid_systematic': True
                            }
                        )
                        regions.append(region)
        
        # Add title block region separately
        title_region = self._create_title_block_region(gray)
        if title_region:
            regions.append(title_region)
        
        logger.info(f"Created {len(regions)} overlapping grid regions")
        return regions
    
    def _calculate_grid_overlaps(self, row: int, col: int, total_rows: int, total_cols: int, overlap_ratio: float) -> Dict[str, Any]:
        """Calculate which grid cells this cell overlaps with"""
        adjacent_cells = []
        
        # Check all 8 directions for adjacent cells
        for dr in [-1, 0, 1]:
            for dc in [-1, 0, 1]:
                if dr == 0 and dc == 0:  # Skip self
                    continue
                    
                adj_row = row + dr
                adj_col = col + dc
                
                # Check bounds
                if 0 <= adj_row < total_rows and 0 <= adj_col < total_cols:
                    direction = self._get_direction_name(dr, dc)
                    adjacent_cells.append({
                        'row': adj_row,
                        'col': adj_col, 
                        'direction': direction,
                        'overlap_expected': overlap_ratio
                    })
        
        return {'adjacent_cells': adjacent_cells}
    
    def _get_direction_name(self, dr: int, dc: int) -> str:
        """Convert row/col delta to direction name"""
        direction_map = {
            (-1, -1): 'top_left', (-1, 0): 'top', (-1, 1): 'top_right',
            (0, -1): 'left',                    (0, 1): 'right',
            (1, -1): 'bottom_left', (1, 0): 'bottom', (1, 1): 'bottom_right'
        }
        return direction_map.get((dr, dc), 'unknown')
    
    def _detect_boundary_connections(self, roi: np.ndarray, 
                                   grid_x: int, grid_y: int, 
                                   width: int, height: int, 
                                   full_image: np.ndarray) -> List[Dict[str, Any]]:
        """Detect lines/connections crossing the boundaries of this grid cell"""
        connections = []
        
        try:
            # Detect lines in the full image around this region
            margin = 20  # Look slightly outside the crop for connections
            
            # Expand region to check for boundary crossings
            check_x = max(0, grid_x - margin)
            check_y = max(0, grid_y - margin)
            check_w = min(full_image.shape[1] - check_x, width + 2 * margin)
            check_h = min(full_image.shape[0] - check_y, height + 2 * margin)
            
            check_roi = full_image[check_y:check_y+check_h, check_x:check_x+check_w]
            
            # Use line detection to find potential connections
            edges = cv2.Canny(check_roi, 50, 150)
            lines = cv2.HoughLinesP(edges, 1, np.pi/180, threshold=50, minLineLength=30, maxLineGap=10)
            
            if lines is not None:
                # Check which lines cross our grid boundaries
                relative_grid_bounds = {
                    'left': grid_x - check_x + margin,
                    'right': grid_x - check_x + margin + width,
                    'top': grid_y - check_y + margin, 
                    'bottom': grid_y - check_y + margin + height
                }
                
                for line in lines:
                    x1, y1, x2, y2 = line[0]
                    
                    # Check if line crosses any of our boundaries
                    crossing_info = self._check_line_boundary_crossing(
                        x1, y1, x2, y2, relative_grid_bounds
                    )
                    
                    if crossing_info:
                        connections.append({
                            'line_coords': (x1, y1, x2, y2),
                            'crosses_boundary': crossing_info['boundary'],
                            'entry_point': crossing_info.get('entry_point'),
                            'exit_point': crossing_info.get('exit_point'),
                            'confidence': 0.7
                        })
            
        except Exception as e:
            logger.warning(f"Connection detection failed: {e}")
        
        return connections[:5]  # Limit to top 5 connections to avoid noise
    
    def _check_line_boundary_crossing(self, x1: int, y1: int, x2: int, y2: int, 
                                    bounds: Dict[str, int]) -> Dict[str, Any]:
        """Check if a line crosses any of the grid cell boundaries"""
        # Simple boundary crossing detection
        left, right, top, bottom = bounds['left'], bounds['right'], bounds['top'], bounds['bottom']
        
        # Check if line endpoints are on different sides of any boundary
        crossings = []
        
        # Check vertical boundaries (left/right)
        if (x1 < left < x2) or (x2 < left < x1):
            crossings.append({'boundary': 'left', 'x': left, 'y': self._interpolate_y(x1, y1, x2, y2, left)})
        if (x1 < right < x2) or (x2 < right < x1):
            crossings.append({'boundary': 'right', 'x': right, 'y': self._interpolate_y(x1, y1, x2, y2, right)})
        
        # Check horizontal boundaries (top/bottom)  
        if (y1 < top < y2) or (y2 < top < y1):
            crossings.append({'boundary': 'top', 'x': self._interpolate_x(x1, y1, x2, y2, top), 'y': top})
        if (y1 < bottom < y2) or (y2 < bottom < y1):
            crossings.append({'boundary': 'bottom', 'x': self._interpolate_x(x1, y1, x2, y2, bottom), 'y': bottom})
        
        if crossings:
            return {
                'boundary': crossings[0]['boundary'],  # Primary boundary
                'crossing_point': (crossings[0]['x'], crossings[0]['y']),
                'total_crossings': len(crossings)
            }
        
        return None
    
    def _interpolate_y(self, x1: int, y1: int, x2: int, y2: int, x: int) -> int:
        """Interpolate Y coordinate for given X on a line"""
        if x2 == x1:
            return y1
        return int(y1 + (y2 - y1) * (x - x1) / (x2 - x1))
    
    def _interpolate_x(self, x1: int, y1: int, x2: int, y2: int, y: int) -> int:
        """Interpolate X coordinate for given Y on a line"""
        if y2 == y1:
            return x1
        return int(x1 + (x2 - x1) * (y - y1) / (y2 - y1))
    
    def _create_overlapping_tiles(self, gray: np.ndarray) -> List[DetectedRegion]:
        """Create adaptive overlapping tiles based on image size"""
        regions = []
        h, w = gray.shape
        
        # Adaptive tile sizing based on image dimensions
        max_dimension = max(w, h)
        
        if max_dimension < 600:
            # Small image: use single tile or 2×2 at most
            effective_tile_size = min(self.tile_size, max_dimension)
            min_viable_size = 100  # Much smaller minimum for small images
        elif max_dimension < 1200:
            # Medium image: use 512×512 tiles
            effective_tile_size = min(512, self.tile_size)
            min_viable_size = 200
        else:
            # Large image: use full configured tile size
            effective_tile_size = self.tile_size
            min_viable_size = self.tile_size // 3  # More flexible minimum
        
        overlap_pixels = int(effective_tile_size * self.overlap_ratio)
        step_size = effective_tile_size - overlap_pixels
        
        # Calculate number of tiles needed
        cols = max(1, (w + step_size - 1) // step_size)
        rows = max(1, (h + step_size - 1) // step_size)
        
        logger.info(f"Image {w}×{h}: Using adaptive tile size {effective_tile_size}×{effective_tile_size}")
        logger.info(f"Creating {rows}×{cols} tiles, overlap: {overlap_pixels}px, step: {step_size}px")
        
        tile_id = 0
        for row in range(rows):
            for col in range(cols):
                # Calculate tile position
                x = col * step_size
                y = row * step_size
                
                # Calculate actual tile size (may be smaller at edges)
                actual_w = min(effective_tile_size, w - x)
                actual_h = min(effective_tile_size, h - y)
                
                # Create tile if it meets minimum viable size
                if actual_w >= min_viable_size and actual_h >= min_viable_size:
                    # Calculate which tiles this overlaps with
                    adjacent_tiles = []
                    
                    # Check all 8 directions for adjacent tiles
                    for dr in [-1, 0, 1]:
                        for dc in [-1, 0, 1]:
                            if dr == 0 and dc == 0:
                                continue
                            adj_row = row + dr
                            adj_col = col + dc
                            if 0 <= adj_row < rows and 0 <= adj_col < cols:
                                adjacent_tiles.append({
                                    'row': adj_row,
                                    'col': adj_col,
                                    'direction': self._get_direction_name(dr, dc)
                                })
                    
                    region = DetectedRegion(
                        x=x, y=y, width=actual_w, height=actual_h,
                        confidence=0.8,  # High confidence for systematic tiling
                        region_type='component_cluster',
                        metadata={
                            'tile_id': tile_id,
                            'grid_position': {'row': row, 'col': col},
                            'tile_size': effective_tile_size,
                            'overlap_pixels': overlap_pixels,
                            'step_size': step_size,
                            'adjacent_tiles': adjacent_tiles,
                            'covers_area': f'row_{row}_col_{col}',
                            'systematic_tiling': True,
                            'adaptive_sizing': True
                        }
                    )
                    regions.append(region)
                    tile_id += 1
        
        logger.info(f"Generated {len(regions)} systematic overlapping tiles")
        return regions
    
    def _create_title_block_region(self, gray: np.ndarray) -> DetectedRegion:
        """Create a region for the title block area"""
        h, w = gray.shape
        
        # Title blocks are typically in the bottom-right corner
        title_x = int(w * 0.75)
        title_y = int(h * 0.7)
        title_w = w - title_x
        title_h = h - title_y
        
        if title_w > 100 and title_h > 100:
            # Check if this area has text content
            roi = gray[title_y:title_y+title_h, title_x:title_x+title_w]
            text_density = self._calculate_text_density(roi)
            
            if text_density > 0.05:  # Has text content
                return DetectedRegion(
                    x=title_x, y=title_y, width=title_w, height=title_h,
                    confidence=text_density * 2,  # Boost confidence for title blocks
                    region_type='text_dense',
                    metadata={
                        'purpose': 'title_block',
                        'expected_content': 'project_info_specifications_drawing_details',
                        'grid_systematic': True,
                        'adjacent_cells': [],  # Title block doesn't overlap with main grid
                        'connection_points': []
                    }
                )
        
        return None