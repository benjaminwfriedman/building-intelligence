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
    
    def __init__(self, min_region_size: int = 50, max_regions: int = 12):
        self.min_region_size = min_region_size
        self.max_regions = max_regions
        
    def detect_regions(self, image: np.ndarray) -> List[DetectedRegion]:
        """
        Main method to detect all types of regions in the image.
        
        Args:
            image: Input image as numpy array (RGB or BGR)
            
        Returns:
            List of detected regions sorted by confidence
        """
        if len(image.shape) == 3:
            gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
        else:
            gray = image.copy()
            
        regions = []
        
        # Detect text-dense regions
        text_regions = self._detect_text_dense_regions(gray)
        regions.extend(text_regions)
        
        # Detect component clusters
        component_regions = self._detect_component_clusters(gray)
        regions.extend(component_regions)
        
        # Detect structural elements
        structural_regions = self._detect_structural_elements(gray)
        regions.extend(structural_regions)
        
        # Remove overlapping regions and sort by confidence
        regions = self._remove_overlaps(regions)
        regions = sorted(regions, key=lambda r: r.confidence, reverse=True)
        
        # Limit to max regions
        regions = regions[:self.max_regions]
        
        logger.info(f"Detected {len(regions)} regions of interest")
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
        
        # Method 3: If no clear riser centers, divide image into systematic grid
        if len(riser_regions) < 3:  # Not enough riser systems detected
            # Create a systematic grid covering the main diagram area (excluding title block)
            main_area_w = int(w * 0.75)  # Exclude right 25% (title block area)
            
            # Create 3x3 grid for comprehensive coverage
            grid_w = main_area_w // 3
            grid_h = h // 3
            
            for row in range(3):
                for col in range(3):
                    grid_x = col * grid_w
                    grid_y = row * grid_h
                    
                    # Check if this grid cell has sufficient content
                    roi = gray[grid_y:grid_y+grid_h, grid_x:grid_x+grid_w]
                    content_density = self._calculate_content_density(roi)
                    
                    if content_density > 0.1:  # Has sufficient diagram content
                        regions.append(DetectedRegion(
                            x=grid_x, y=grid_y, width=grid_w, height=grid_h,
                            confidence=content_density,
                            region_type='component_cluster',
                            metadata={'detection_method': 'grid_systematic', 'content_density': content_density}
                        ))
        else:
            # Use detected riser centers
            for i, (x, y, w_riser, h_riser) in enumerate(riser_regions):
                # Calculate confidence based on line density in region
                roi = gray[y:y+h_riser, x:x+w_riser]
                confidence = self._calculate_component_confidence(roi)
                
                regions.append(DetectedRegion(
                    x=x, y=y, width=w_riser, height=h_riser,
                    confidence=confidence,
                    region_type='component_cluster',
                    metadata={'detection_method': 'riser_center', 'riser_id': i}
                ))
        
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