import cv2
import numpy as np
import logging
from typing import List, Tuple, Dict, Any
from dataclasses import dataclass
from region_detector import DetectedRegion

logger = logging.getLogger(__name__)

@dataclass
class PositionedCrop:
    """Represents a cropped image with its global position information"""
    image: np.ndarray
    global_x: int
    global_y: int
    global_width: int
    global_height: int
    crop_x: int
    crop_y: int
    crop_width: int
    crop_height: int
    scale_factor: float
    region_type: str
    confidence: float
    metadata: Dict[str, Any]
    overlap_regions: List[str] = None  # IDs of overlapping crops
    connection_points: List[Dict[str, Any]] = None  # Connection info at boundaries
    
    def __post_init__(self):
        """Initialize optional fields"""
        if self.overlap_regions is None:
            self.overlap_regions = []
        if self.connection_points is None:
            self.connection_points = []
    
    @property
    def global_bounds(self) -> Tuple[int, int, int, int]:
        """Get global bounds as (x, y, width, height)"""
        return (self.crop_x, self.crop_y, self.crop_width, self.crop_height)
    
    @property
    def global_center(self) -> Tuple[float, float]:
        """Get global center coordinates"""
        return (
            self.crop_x + self.crop_width / 2,
            self.crop_y + self.crop_height / 2
        )

class PositionAwareCropper:
    """
    Creates intelligent crops from detected regions while maintaining
    global coordinate information for spatial relationship analysis.
    """
    
    def __init__(self, 
                 min_crop_size: int = 256,
                 max_crop_size: int = 1024,
                 overlap_margin: int = 50,
                 enhancement_factor: float = 2.0):
        self.min_crop_size = min_crop_size
        self.max_crop_size = max_crop_size
        self.overlap_margin = overlap_margin
        self.enhancement_factor = enhancement_factor
        
    def create_positioned_crops(self, 
                              image: np.ndarray, 
                              regions: List[DetectedRegion]) -> List[PositionedCrop]:
        """
        Create enhanced crops from detected regions with position tracking.
        
        Args:
            image: Original full image
            regions: List of detected regions to crop
            
        Returns:
            List of positioned crops with global coordinate information
        """
        crops = []
        image_height, image_width = image.shape[:2]
        
        logger.info(f"Creating crops for {len(regions)} detected regions")
        
        for region in regions:
            # Calculate enhanced crop bounds
            crop_bounds = self._calculate_enhanced_crop_bounds(
                region, image_width, image_height
            )
            
            crop_x, crop_y, crop_w, crop_h = crop_bounds
            
            # Extract the crop
            crop_image = image[crop_y:crop_y+crop_h, crop_x:crop_x+crop_w]
            
            if crop_image.size == 0:
                logger.warning(f"Empty crop for region at ({region.x}, {region.y})")
                continue
            
            # Enhance the crop for better OCR
            enhanced_crop = self._enhance_crop_for_ocr(crop_image, region.region_type)
            
            # Calculate scale factor
            original_area = region.width * region.height
            crop_area = crop_w * crop_h
            scale_factor = np.sqrt(crop_area / original_area) if original_area > 0 else 1.0
            
            positioned_crop = PositionedCrop(
                image=enhanced_crop,
                global_x=crop_x,
                global_y=crop_y,
                global_width=image_width,
                global_height=image_height,
                crop_x=crop_x,
                crop_y=crop_y,
                crop_width=crop_w,
                crop_height=crop_h,
                scale_factor=scale_factor,
                region_type=region.region_type,
                confidence=region.confidence,
                metadata={
                    **region.metadata,
                    'original_region_bounds': (region.x, region.y, region.width, region.height),
                    'enhancement_applied': True
                }
            )
            
            crops.append(positioned_crop)
            
        # Add overlap and connection tracking for LLM-planned crops
        if regions and hasattr(regions[0], 'metadata') and regions[0].metadata.get('llm_planned'):
            crops = self._add_overlap_and_connections(crops, regions)
        
        logger.info(f"Created {len(crops)} positioned crops")
        return crops
    
    def _calculate_enhanced_crop_bounds(self, 
                                     region: DetectedRegion, 
                                     image_width: int, 
                                     image_height: int) -> Tuple[int, int, int, int]:
        """
        Calculate enhanced crop bounds around a region for better analysis.
        Includes padding and size optimization for the specific region type.
        """
        # Start with the detected region
        x, y, w, h = region.x, region.y, region.width, region.height
        
        # Add padding based on region type
        if region.region_type == 'text_dense':
            # More padding for text to capture context
            padding = max(30, min(w, h) // 4)
        elif region.region_type == 'component_cluster':
            # Medium padding to capture connections
            padding = max(20, min(w, h) // 6)
        else:  # structural
            # Less padding for structural elements
            padding = max(10, min(w, h) // 8)
        
        # Apply padding
        x = max(0, x - padding)
        y = max(0, y - padding)
        w = min(image_width - x, w + 2 * padding)
        h = min(image_height - y, h + 2 * padding)
        
        # Ensure minimum size for effective processing
        if w < self.min_crop_size or h < self.min_crop_size:
            # Expand to minimum size
            target_size = max(self.min_crop_size, max(w, h))
            
            # Center the expansion
            center_x = x + w // 2
            center_y = y + h // 2
            
            new_x = max(0, center_x - target_size // 2)
            new_y = max(0, center_y - target_size // 2)
            new_w = min(image_width - new_x, target_size)
            new_h = min(image_height - new_y, target_size)
            
            x, y, w, h = new_x, new_y, new_w, new_h
        
        # Ensure we don't exceed maximum crop size
        if w > self.max_crop_size or h > self.max_crop_size:
            scale_down = min(self.max_crop_size / w, self.max_crop_size / h)
            
            new_w = int(w * scale_down)
            new_h = int(h * scale_down)
            
            # Keep centered on the original region
            center_x = region.x + region.width // 2
            center_y = region.y + region.height // 2
            
            x = max(0, center_x - new_w // 2)
            y = max(0, center_y - new_h // 2)
            w = min(image_width - x, new_w)
            h = min(image_height - y, new_h)
        
        return (x, y, w, h)
    
    def _enhance_crop_for_ocr(self, crop: np.ndarray, region_type: str) -> np.ndarray:
        """
        Apply enhancement techniques based on region type for better OCR/analysis.
        """
        enhanced = crop.copy()
        
        # Convert to grayscale if needed for processing
        if len(enhanced.shape) == 3:
            gray = cv2.cvtColor(enhanced, cv2.COLOR_RGB2GRAY)
        else:
            gray = enhanced.copy()
        
        if region_type == 'text_dense':
            # Enhance text regions
            enhanced = self._enhance_for_text(gray)
        elif region_type == 'component_cluster':
            # Enhance component visibility
            enhanced = self._enhance_for_components(gray)
        else:  # structural
            # Enhance lines and boundaries
            enhanced = self._enhance_for_structure(gray)
        
        # Convert back to RGB for consistency
        if len(enhanced.shape) == 2:
            enhanced = cv2.cvtColor(enhanced, cv2.COLOR_GRAY2RGB)
        
        return enhanced
    
    def _enhance_for_text(self, gray: np.ndarray) -> np.ndarray:
        """Enhance image for better text recognition"""
        # Adaptive histogram equalization for better contrast
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8,8))
        enhanced = clahe.apply(gray)
        
        # Slight denoising while preserving text edges
        enhanced = cv2.bilateralFilter(enhanced, 5, 80, 80)
        
        # Sharpen text
        kernel = np.array([[-1,-1,-1], [-1,9,-1], [-1,-1,-1]])
        enhanced = cv2.filter2D(enhanced, -1, kernel)
        
        return enhanced
    
    def _enhance_for_components(self, gray: np.ndarray) -> np.ndarray:
        """Enhance image for better component detection"""
        # Moderate contrast enhancement
        clahe = cv2.createCLAHE(clipLimit=1.5, tileGridSize=(8,8))
        enhanced = clahe.apply(gray)
        
        # Edge preservation
        enhanced = cv2.bilateralFilter(enhanced, 9, 75, 75)
        
        return enhanced
    
    def _enhance_for_structure(self, gray: np.ndarray) -> np.ndarray:
        """Enhance image for better structural element detection"""
        # Strong contrast for line detection
        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8,8))
        enhanced = clahe.apply(gray)
        
        # Light denoising
        enhanced = cv2.medianBlur(enhanced, 3)
        
        return enhanced
    
    def get_overlap_regions(self, crops: List[PositionedCrop], 
                          overlap_threshold: float = 0.1) -> List[Tuple[int, int, float]]:
        """
        Find overlapping regions between crops for boundary analysis.
        
        Returns:
            List of (crop1_idx, crop2_idx, overlap_ratio) tuples
        """
        overlaps = []
        
        for i in range(len(crops)):
            for j in range(i + 1, len(crops)):
                overlap_ratio = self._calculate_crop_overlap(crops[i], crops[j])
                if overlap_ratio > overlap_threshold:
                    overlaps.append((i, j, overlap_ratio))
        
        return overlaps
    
    def _calculate_crop_overlap(self, crop1: PositionedCrop, crop2: PositionedCrop) -> float:
        """Calculate overlap ratio between two crops"""
        x1, y1, w1, h1 = crop1.global_bounds
        x2, y2, w2, h2 = crop2.global_bounds
        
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
    
    def get_relative_position(self, crop: PositionedCrop) -> Dict[str, float]:
        """
        Get relative position information for a crop within the global image.
        
        Returns:
            Dictionary with normalized position metrics
        """
        center_x, center_y = crop.global_center
        
        return {
            'relative_center_x': center_x / crop.global_width,
            'relative_center_y': center_y / crop.global_height,
            'relative_left': crop.crop_x / crop.global_width,
            'relative_top': crop.crop_y / crop.global_height,
            'relative_width': crop.crop_width / crop.global_width,
            'relative_height': crop.crop_height / crop.global_height
        }
    
    def create_global_context_summary(self, crops: List[PositionedCrop]) -> Dict[str, Any]:
        """
        Create a summary of global context for use in AI prompts.
        """
        if not crops:
            return {}
        
        # Calculate global statistics
        total_coverage = sum(crop.crop_width * crop.crop_height for crop in crops)
        total_area = crops[0].global_width * crops[0].global_height
        coverage_ratio = total_coverage / total_area
        
        # Region type distribution
        region_types = {}
        for crop in crops:
            region_types[crop.region_type] = region_types.get(crop.region_type, 0) + 1
        
        # Spatial distribution
        centers = [crop.global_center for crop in crops]
        avg_center_x = sum(c[0] for c in centers) / len(centers)
        avg_center_y = sum(c[1] for c in centers) / len(centers)
        
        return {
            'total_crops': len(crops),
            'coverage_ratio': coverage_ratio,
            'region_type_distribution': region_types,
            'average_center': (avg_center_x / crops[0].global_width, 
                             avg_center_y / crops[0].global_height),
            'global_dimensions': (crops[0].global_width, crops[0].global_height)
        }
    
    def _add_overlap_and_connections(self, crops: List[PositionedCrop], regions: List[DetectedRegion]) -> List[PositionedCrop]:
        """Add overlap tracking and connection point analysis for LLM-planned crops"""
        try:
            # Map regions to crops for metadata lookup
            region_metadata = {i: region.metadata for i, region in enumerate(regions)}
            
            # Add overlap information from LLM planning
            for i, crop in enumerate(crops):
                if i < len(regions):
                    region_meta = region_metadata.get(i, {})
                    
                    # Add overlap information from LLM planning
                    crop.overlap_regions = region_meta.get('overlap_with', [])
                    
                    # Add connection points from LLM analysis
                    connection_descriptions = region_meta.get('connection_points', [])
                    crop.connection_points = [
                        {
                            'description': desc,
                            'crop_boundary': self._determine_boundary_location(desc, crop),
                            'confidence': 0.8
                        } for desc in connection_descriptions
                    ]
                    
                    # Update metadata with connection info
                    crop.metadata.update({
                        'llm_purpose': region_meta.get('purpose', ''),
                        'expected_content': region_meta.get('expected_content', ''),
                        'overlap_count': len(crop.overlap_regions),
                        'connection_count': len(crop.connection_points)
                    })
            
            # Detect actual overlaps between crops
            for i, crop1 in enumerate(crops):
                for j, crop2 in enumerate(crops[i+1:], i+1):
                    overlap_ratio = self._calculate_crop_overlap(crop1, crop2)
                    if overlap_ratio > 0.1:  # 10% overlap threshold
                        # Add bidirectional overlap tracking
                        crop_id_1 = crop1.metadata.get('crop_id', f'crop_{i}')
                        crop_id_2 = crop2.metadata.get('crop_id', f'crop_{j}')
                        
                        if crop_id_2 not in crop1.overlap_regions:
                            crop1.overlap_regions.append(crop_id_2)
                        if crop_id_1 not in crop2.overlap_regions:
                            crop2.overlap_regions.append(crop_id_1)
                        
                        # Add overlap metadata
                        overlap_info = {
                            'overlap_ratio': overlap_ratio,
                            'overlap_area': self._calculate_overlap_area(crop1, crop2)
                        }
                        crop1.metadata[f'overlap_with_{crop_id_2}'] = overlap_info
                        crop2.metadata[f'overlap_with_{crop_id_1}'] = overlap_info
            
            logger.info(f"Added overlap and connection tracking to {len(crops)} LLM-planned crops")
            return crops
            
        except Exception as e:
            logger.warning(f"Failed to add overlap tracking: {e}")
            return crops
    
    def _determine_boundary_location(self, description: str, crop: PositionedCrop) -> str:
        """Determine which boundary a connection description refers to"""
        desc_lower = description.lower()
        
        if 'top' in desc_lower or 'above' in desc_lower or 'upper' in desc_lower:
            return 'top'
        elif 'bottom' in desc_lower or 'below' in desc_lower or 'lower' in desc_lower:
            return 'bottom'
        elif 'left' in desc_lower or 'west' in desc_lower:
            return 'left'
        elif 'right' in desc_lower or 'east' in desc_lower:
            return 'right'
        else:
            return 'unknown'
    
    def _calculate_overlap_area(self, crop1: PositionedCrop, crop2: PositionedCrop) -> Dict[str, int]:
        """Calculate the actual overlap area between two crops"""
        x1, y1, w1, h1 = crop1.global_bounds
        x2, y2, w2, h2 = crop2.global_bounds
        
        # Calculate intersection
        x_left = max(x1, x2)
        y_top = max(y1, y2)
        x_right = min(x1 + w1, x2 + w2)
        y_bottom = min(y1 + h1, y2 + h2)
        
        if x_right > x_left and y_bottom > y_top:
            return {
                'x': x_left,
                'y': y_top,
                'width': x_right - x_left,
                'height': y_bottom - y_top
            }
        else:
            return {'x': 0, 'y': 0, 'width': 0, 'height': 0}