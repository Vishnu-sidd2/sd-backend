"""
Gentle PDF Cleaner for Handwritten Text
Minimal processing to preserve handwritten content while improving readability for AI
"""

import cv2
import numpy as np
import pdf2image
from PIL import Image, ImageEnhance, ImageFilter
import os
import logging
from pathlib import Path
from typing import List, Optional

logger = logging.getLogger(__name__)

class PDFCleaner:
    def __init__(self, dpi: int = 300, processing_mode: str = 'gentle'):
        """
        Initialize the PDF cleaner
        
        Args:
            dpi: DPI for image conversion (higher = better quality but larger file size)
            processing_mode: 'gentle' for standard cleaning, 'minimal' for light processing
        """
        self.dpi = dpi
        self.processing_mode = processing_mode.lower()
        
    def convert_pdf_to_images(self, pdf_path: str) -> List[Image.Image]:
        """Convert PDF pages to images for processing"""
        try:
            logger.info(f"Converting PDF to images at {self.dpi} DPI...")
            images = pdf2image.convert_from_path(
                pdf_path,
                dpi=self.dpi,
                fmt='PNG',
                thread_count=4,
                poppler_path=None
            )
            logger.info(f"Successfully converted {len(images)} pages")
            return images
        except Exception as e:
            logger.error(f"Failed to convert PDF: {e}")
            raise
    
    def detect_skew_angle_conservative(self, image: Image.Image) -> float:
        """Conservative skew detection - only corrects obvious skew"""
        cv_image = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
        gray = cv2.cvtColor(cv_image, cv2.COLOR_BGR2GRAY)
        
        # Use gentler edge detection
        edges = cv2.Canny(gray, 30, 100, apertureSize=3)
        
        # Detect lines
        lines = cv2.HoughLines(edges, 1, np.pi/180, threshold=150)
        
        if lines is None:
            return 0.0
        
        angles = []
        for rho, theta in lines[:, 0]:
            angle = np.degrees(theta) - 90
            if -15 <= angle <= 15:  # Only consider small skew angles
                angles.append(angle)
        
        if not angles:
            return 0.0
        
        skew_angle = float(np.median(angles))
        
        # Only correct if skew is significant (>2 degrees)
        if abs(skew_angle) < 2.0:
            logger.debug("Skew angle too small, skipping deskewing")
            return 0.0
        
        logger.info(f"Detected skew angle: {skew_angle:.2f} degrees")
        return skew_angle
    
    def gentle_deskew(self, image: Image.Image) -> Image.Image:
        """Gentle deskewing that preserves content"""
        angle = self.detect_skew_angle_conservative(image)
        
        if abs(angle) < 2.0:
            return image
        
        # Rotate with high-quality interpolation
        rotated = image.rotate(-angle, expand=True, fillcolor='white', resample=Image.LANCZOS)
        logger.info(f"Gently deskewed image by {angle:.2f} degrees")
        return rotated
    
    def gentle_noise_removal(self, image: Image.Image) -> Image.Image:
        """Very light noise removal that preserves thin handwritten strokes"""
        img_array = np.array(image)
        
        # Only apply very light median filtering
        if len(img_array.shape) == 3:
            # For color images, process each channel separately
            denoised = np.zeros_like(img_array)
            for i in range(3):
                denoised[:,:,i] = cv2.medianBlur(img_array[:,:,i], 3)
        else:
            # For grayscale
            denoised = cv2.medianBlur(img_array, 3)
        
        cleaned_image = Image.fromarray(denoised)
        logger.debug("Applied gentle noise removal")
        return cleaned_image
    
    def enhance_contrast_gently(self, image: Image.Image) -> Image.Image:
        """Gentle contrast enhancement that doesn't blow out details"""
        # Very conservative contrast enhancement
        contrast_enhancer = ImageEnhance.Contrast(image)
        enhanced = contrast_enhancer.enhance(1.1)  # Only 10% increase
        
        # Slight sharpness enhancement
        sharpness_enhancer = ImageEnhance.Sharpness(enhanced)
        enhanced = sharpness_enhancer.enhance(1.05)  # Only 5% increase
        
        logger.debug("Applied gentle contrast enhancement")
        return enhanced
    
    def smart_crop(self, image: Image.Image) -> Image.Image:
        """Intelligent cropping that preserves all content"""
        # Convert to grayscale for analysis
        if image.mode == 'RGB':
            gray = image.convert('L')
        else:
            gray = image
        
        img_array = np.array(gray)
        
        # Find content boundaries using a very low threshold
        _, binary = cv2.threshold(img_array, 240, 255, cv2.THRESH_BINARY_INV)
        
        # Find all non-zero pixels (content)
        coords = np.column_stack(np.where(binary > 0))
        
        if len(coords) == 0:
            logger.debug("No content detected, keeping original image")
            return image
        
        # Get bounding box with generous margins
        y_min, x_min = coords.min(axis=0)
        y_max, x_max = coords.max(axis=0)
        
        # Add generous margins (5% of image dimensions)
        margin_x = max(20, int(image.width * 0.05))
        margin_y = max(20, int(image.height * 0.05))
        
        x_min = max(0, x_min - margin_x)
        y_min = max(0, y_min - margin_y)
        x_max = min(image.width, x_max + margin_x)
        y_max = min(image.height, y_max + margin_y)
        
        cropped = image.crop((x_min, y_min, x_max, y_max))
        logger.debug(f"Smart cropped to preserve content: {x_max-x_min}x{y_max-y_min}")
        return cropped
    
    def process_single_image_gently(self, image: Image.Image, page_num: int = 0) -> Image.Image:
        """Gentle processing that preserves handwritten content"""
        logger.info(f"Gently processing page {page_num + 1}...")
        
        # Step 1: Smart cropping (very conservative)
        processed = self.smart_crop(image)
        
        # Step 2: Gentle deskewing (only if really needed)
        processed = self.gentle_deskew(processed)
        
        # Step 3: Very light noise removal
        processed = self.gentle_noise_removal(processed)
        
        # Step 4: Gentle contrast enhancement
        processed = self.enhance_contrast_gently(processed)
        
        logger.info(f"Completed gentle processing of page {page_num + 1}")
        return processed
    
    def minimal_process(self, image: Image.Image, page_num: int = 0) -> Image.Image:
        """Minimal processing - just basic cleanup"""
        logger.info(f"Minimal processing page {page_num + 1}...")
        
        # Only apply the gentlest possible processing
        # 1. Very light noise removal
        processed = self.gentle_noise_removal(image)
        
        # 2. Tiny contrast boost
        contrast_enhancer = ImageEnhance.Contrast(processed)
        processed = contrast_enhancer.enhance(1.05)
        
        logger.info(f"Completed minimal processing of page {page_num + 1}")
        return processed
    
    def clean_pdf(self, input_pdf: str, output_pdf: Optional[str] = None) -> str:
        """
        Clean a PDF document to improve OCR accuracy for handwritten text
        
        Args:
            input_pdf: Path to input PDF file
            output_pdf: Path to save cleaned PDF (default: input_cleaned.pdf)
            
        Returns:
            Path to the cleaned PDF file
        """
        input_path = Path(input_pdf)
        if not input_path.exists():
            raise FileNotFoundError(f"Input PDF not found: {input_pdf}")
        
        # Set default output path if not provided
        if output_pdf is None:
            output_path = input_path.parent / f"{input_path.stem}_cleaned{input_path.suffix}"
        else:
            output_path = Path(output_pdf)
        
        try:
            # Convert PDF to images
            images = self.convert_pdf_to_images(str(input_path))
            if not images:
                raise ValueError("Failed to convert PDF to images")
            
            # Process each page
            processed_images = []
            for i, image in enumerate(images):
                if self.processing_mode == 'minimal':
                    processed_image = self.minimal_process(image, i)
                else:  # gentle
                    processed_image = self.process_single_image_gently(image, i)
                processed_images.append(processed_image)
            
            # Save as PDF
            if processed_images:
                # Convert all images to RGB mode for PDF
                rgb_images = []
                for img in processed_images:
                    if img.mode != 'RGB':
                        rgb_images.append(img.convert('RGB'))
                    else:
                        rgb_images.append(img)
                
                # Save as PDF with high quality
                rgb_images[0].save(
                    output_path,
                    save_all=True,
                    append_images=rgb_images[1:],
                    format='PDF',
                    resolution=self.dpi,
                    quality=95  # High quality preservation
                )
                
                logger.info(f"Saved cleaned PDF to: {output_path}")
                return str(output_path)
            
        except Exception as e:
            logger.error(f"Error cleaning PDF: {e}")
            raise
        
        return ""

# Helper function for easy usage
def clean_handwritten_pdf(
    input_pdf: str, 
    output_pdf: Optional[str] = None, 
    dpi: int = 300, 
    mode: str = 'gentle'
) -> str:
    """
    Clean a handwritten PDF document
    
    Args:
        input_pdf: Path to input PDF file
        output_pdf: Path to save cleaned PDF (default: input_cleaned.pdf)
        dpi: DPI for image conversion (higher = better quality but larger file size)
        mode: 'gentle' for standard cleaning, 'minimal' for light processing
        
    Returns:
        Path to the cleaned PDF file
    """
    cleaner = PDFCleaner(dpi=dpi, processing_mode=mode)
    return cleaner.clean_pdf(input_pdf, output_pdf)
