import io
import base64
import logging
from pathlib import Path
from typing import Tuple, Optional, List, Dict, Any
import fitz  # PyMuPDF
from PIL import Image
import numpy as np
from config import Config

logger = logging.getLogger(__name__)

class DocumentProcessor:
    def __init__(self, enable_multi_scale: bool = True, enable_llm_planning: bool = False, tile_size: int = 1024, overlap_ratio: float = 0.25):
        self.max_size = Config.MAX_FILE_SIZE
        self.allowed_extensions = Config.ALLOWED_EXTENSIONS
        self.enable_multi_scale = enable_multi_scale
        self.enable_llm_planning = enable_llm_planning
        self.tile_size = tile_size
        self.overlap_ratio = overlap_ratio
        
        if enable_multi_scale:
            from region_detector import RegionDetector
            from position_aware_cropper import PositionAwareCropper
            self.region_detector = RegionDetector(tile_size=tile_size, overlap_ratio=overlap_ratio)
            self.cropper = PositionAwareCropper()
    
    def validate_file(self, filename: str, content_length: int) -> bool:
        file_ext = Path(filename).suffix.lower()
        
        if file_ext not in self.allowed_extensions:
            raise ValueError(f"Unsupported file type: {file_ext}")
        
        if content_length > self.max_size:
            raise ValueError(f"File size {content_length} exceeds maximum {self.max_size}")
        
        return True
    
    def process_pdf(self, pdf_bytes: bytes) -> Tuple[str, str]:
        try:
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            
            # Extract text
            text_content = ""
            for page_num in range(len(doc)):
                page = doc[page_num]
                text_content += page.get_text()
            
            # Convert first page to image for vision analysis
            page = doc[0]  # First page
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # 2x zoom for better quality
            img_data = pix.tobytes("png")
            
            # Convert to base64 for OpenAI API
            img_base64 = base64.b64encode(img_data).decode('utf-8')
            
            doc.close()
            logger.info(f"Processed PDF: {len(doc)} pages, {len(text_content)} characters of text")
            
            return img_base64, text_content
            
        except Exception as e:
            logger.error(f"PDF processing error: {e}")
            raise ValueError(f"Failed to process PDF: {e}")
    
    def process_image(self, image_bytes: bytes) -> str:
        """Process image - now keeps original quality, only resizes for GPT output"""
        try:
            # Open and validate image
            image = Image.open(io.BytesIO(image_bytes))
            
            # Convert to RGB if necessary
            if image.mode != 'RGB':
                image = image.convert('RGB')
            
            # Keep original size for region detection and cropping
            # Only resize for GPT API if needed
            gpt_image = self._prepare_image_for_gpt(image)
            
            # Convert to base64
            buffer = io.BytesIO()
            gpt_image.save(buffer, format='PNG', optimize=True)
            img_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
            
            logger.info(f"Processed image: original {image.size} -> GPT {gpt_image.size}, {len(img_base64)} base64 chars")
            
            return img_base64
            
        except Exception as e:
            logger.error(f"Image processing error: {e}")
            raise ValueError(f"Failed to process image: {e}")
    
    def _prepare_image_for_gpt(self, image: Image.Image, max_size: tuple = (1024, 1024)) -> Image.Image:
        """Prepare image for GPT API by resizing if necessary"""
        if image.size[0] > max_size[0] or image.size[1] > max_size[1]:
            resized_image = image.copy()
            resized_image.thumbnail(max_size, Image.Resampling.LANCZOS)
            return resized_image
        return image
    
    def _create_multi_scale_analysis(self, image_b64: str, original_image_bytes: bytes) -> List[Any]:
        """Create positioned crops using ORIGINAL high-quality image for region detection"""
        try:
            from position_aware_cropper import PositionedCrop
            # Use original image bytes for high-quality region detection
            original_image = Image.open(io.BytesIO(original_image_bytes))
            if original_image.mode != 'RGB':
                original_image = original_image.convert('RGB')
            image_np = np.array(original_image)
            
            # Detect regions of interest with configurable LLM planning
            regions = self.region_detector.detect_regions(image_np, use_llm_planning=self.enable_llm_planning)
            
            if not regions:
                logger.info("No regions detected, skipping multi-scale analysis")
                return []
            
            # Create positioned crops
            positioned_crops = self.cropper.create_positioned_crops(image_np, regions)
            
            logger.info(f"Created {len(positioned_crops)} positioned crops from original {original_image.size} image")
            return positioned_crops
            
        except Exception as e:
            logger.warning(f"Multi-scale analysis failed: {e}, falling back to single-scale")
            return []
    
    def _create_multi_scale_analysis_from_pdf(self, pdf_bytes: bytes) -> List[Any]:
        """Create positioned crops from PDF using original quality"""
        try:
            from position_aware_cropper import PositionedCrop
            import fitz
            
            # Open PDF and get first page at high resolution
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            page = doc[0]
            # Use higher resolution matrix for better region detection
            pix = page.get_pixmap(matrix=fitz.Matrix(3, 3))  # 3x zoom instead of 2x
            img_data = pix.tobytes("png")
            
            # Convert to PIL Image
            original_image = Image.open(io.BytesIO(img_data))
            if original_image.mode != 'RGB':
                original_image = original_image.convert('RGB')
            image_np = np.array(original_image)
            
            # Detect regions on high-quality image
            regions = self.region_detector.detect_regions(image_np)
            
            if not regions:
                logger.info("No regions detected in PDF, skipping multi-scale analysis")
                doc.close()
                return []
            
            # Create positioned crops from high-quality image
            positioned_crops = self.cropper.create_positioned_crops(image_np, regions)
            
            doc.close()
            logger.info(f"Created {len(positioned_crops)} positioned crops from high-res PDF page {original_image.size}")
            return positioned_crops
            
        except Exception as e:
            logger.warning(f"PDF multi-scale analysis failed: {e}, falling back to single-scale")
            return []
    
    def get_crop_summary(self, positioned_crops: List[Any]) -> Dict[str, Any]:
        """Get summary information about the positioned crops"""
        if not positioned_crops:
            return {'total_crops': 0}
        
        region_types = {}
        total_confidence = 0
        
        for crop in positioned_crops:
            region_types[crop.region_type] = region_types.get(crop.region_type, 0) + 1
            total_confidence += crop.confidence
        
        return {
            'total_crops': len(positioned_crops),
            'region_type_distribution': region_types,
            'average_confidence': total_confidence / len(positioned_crops),
            'global_dimensions': {
                'width': positioned_crops[0].global_width,
                'height': positioned_crops[0].global_height
            }
        }
    
    def process_file_legacy(self, filename: str, file_bytes: bytes) -> Tuple[str, Optional[str]]:
        """Legacy interface for backward compatibility"""
        image_b64, text_content, _ = self.process_file(filename, file_bytes)
        return image_b64, text_content
    
    def process_file(self, filename: str, file_bytes: bytes) -> Tuple[str, Optional[str], Optional[List[Any]]]:
        """Process file and return image, text, and optionally positioned crops for multi-scale analysis"""
        self.validate_file(filename, len(file_bytes))
        
        file_ext = Path(filename).suffix.lower()
        
        if file_ext == '.pdf':
            image_b64, text_content = self.process_pdf(file_bytes)
            # For PDF, we need to extract the original page for multi-scale analysis
            positioned_crops = self._create_multi_scale_analysis_from_pdf(file_bytes) if self.enable_multi_scale else None
            return image_b64, text_content, positioned_crops
        elif file_ext in {'.png', '.jpg', '.jpeg'}:
            image_b64 = self.process_image(file_bytes)
            # Use original image bytes for high-quality region detection
            positioned_crops = self._create_multi_scale_analysis(image_b64, file_bytes) if self.enable_multi_scale else None
            return image_b64, None, positioned_crops
        else:
            raise ValueError(f"Unsupported file extension: {file_ext}")