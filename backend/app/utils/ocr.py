"""
Meezan OCR Utilities
Optional OCR processing for scanned documents
Requires: ocrmypdf (install separately: pip install ocrmypdf)
"""

import os
import subprocess
import tempfile
from typing import Optional


def ocr_pdf(input_path: str, output_path: Optional[str] = None, language: str = "ara+eng") -> str:
    """
    Apply OCR to a PDF file using ocrmypdf.
    
    Args:
        input_path: Path to input PDF
        output_path: Path for output PDF (defaults to input with _ocr suffix)
        language: OCR language(s) - default is Arabic + English
    
    Returns:
        Path to OCR'd PDF
    
    Raises:
        RuntimeError: If ocrmypdf is not installed or fails
    """
    if not output_path:
        base, ext = os.path.splitext(input_path)
        output_path = f"{base}_ocr{ext}"
    
    try:
        # Check if ocrmypdf is available
        result = subprocess.run(
            ["ocrmypdf", "--version"],
            capture_output=True,
            text=True
        )
        if result.returncode != 0:
            raise RuntimeError("ocrmypdf not found. Install with: pip install ocrmypdf")
    except FileNotFoundError:
        raise RuntimeError(
            "ocrmypdf not found. Install with:\n"
            "  pip install ocrmypdf\n"
            "  # Also requires tesseract: brew install tesseract tesseract-lang"
        )
    
    # Run OCR
    cmd = [
        "ocrmypdf",
        "--language", language,
        "--skip-text",  # Skip pages that already have text
        "--optimize", "1",
        "--output-type", "pdf",
        input_path,
        output_path
    ]
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    
    if result.returncode != 0:
        raise RuntimeError(f"OCR failed: {result.stderr}")
    
    return output_path


def is_ocrmypdf_available() -> bool:
    """Check if ocrmypdf is installed and available"""
    try:
        result = subprocess.run(
            ["ocrmypdf", "--version"],
            capture_output=True,
            text=True
        )
        return result.returncode == 0
    except FileNotFoundError:
        return False


def get_ocr_instructions() -> str:
    """Get instructions for installing OCR dependencies"""
    return """
OCR Installation Instructions (macOS):
======================================

1. Install Tesseract OCR engine:
   brew install tesseract tesseract-lang

2. Install ocrmypdf Python package:
   pip install ocrmypdf

3. Verify installation:
   ocrmypdf --version

For Arabic OCR support, ensure Arabic language data is installed:
   brew install tesseract-lang
   # This includes Arabic (ara) language pack

Usage:
   ocrmypdf --language ara+eng input.pdf output.pdf
"""
