"""
Meezan PDF Text Extraction
Uses pdfplumber as primary, with OCR fallback option
"""

import os
from typing import List, Optional

import pdfplumber

from app.config import get_settings
from app.utils.ocr import ocr_pdf, is_ocrmypdf_available

settings = get_settings()


def extract_pdf_text(file_path: str) -> List[str]:
    """
    Extract text from PDF file, page by page.
    
    Args:
        file_path: Path to PDF file
    
    Returns:
        List of strings, one per page
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"PDF file not found: {file_path}")
    
    pages_text = []
    
    try:
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                text = page.extract_text() or ""
                pages_text.append(text)
    except Exception as e:
        print(f"Error extracting PDF text: {e}")
        # Try fallback with PyMuPDF
        pages_text = extract_pdf_text_pymupdf(file_path)
    if settings.enable_ocr_fallback and is_ocrmypdf_available():
        has_text = any((p or "").strip() for p in pages_text)
        if not has_text:
            try:
                ocr_path = ocr_pdf(file_path, language=settings.ocr_language)
                pages_text = extract_pdf_text_pymupdf(ocr_path)
            except Exception as e:
                print(f"OCR fallback failed: {e}")
    return pages_text


def extract_pdf_text_pymupdf(file_path: str) -> List[str]:
    """
    Fallback PDF extraction using PyMuPDF (fitz).
    
    Args:
        file_path: Path to PDF file
    
    Returns:
        List of strings, one per page
    """
    try:
        import fitz  # PyMuPDF
        
        pages_text = []
        doc = fitz.open(file_path)
        
        for page in doc:
            text = page.get_text()
            pages_text.append(text)
        
        doc.close()
        return pages_text
    except Exception as e:
        print(f"PyMuPDF extraction failed: {e}")
        return []


def get_pdf_page_count(file_path: str) -> int:
    """Get the number of pages in a PDF"""
    try:
        with pdfplumber.open(file_path) as pdf:
            return len(pdf.pages)
    except Exception:
        try:
            import fitz
            doc = fitz.open(file_path)
            count = len(doc)
            doc.close()
            return count
        except Exception:
            return 0


def is_pdf_text_extractable(file_path: str) -> bool:
    """
    Check if PDF has extractable text or is scanned/image-based.
    
    Returns:
        True if text is extractable, False if OCR is needed
    """
    try:
        with pdfplumber.open(file_path) as pdf:
            # Check first few pages for text
            for page in pdf.pages[:3]:
                text = page.extract_text()
                if text and len(text.strip()) > 50:
                    return True
        return False
    except Exception:
        return False
