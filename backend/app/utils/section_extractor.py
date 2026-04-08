"""
Meezan Section Extractor
Extracts structured sections from Arabic judicial documents.
"""

import re
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field


@dataclass
class Section:
    """Represents an extracted section from a document."""
    name: str
    name_ar: str
    content: str
    start_page: int
    end_page: int
    char_start: int
    char_end: int
    confidence: float = 1.0


# Section patterns for UAE judicial documents
SECTION_PATTERNS = {
    "case_info": {
        "name_ar": "معلومات القضية",
        "patterns": [
            r"(رقم\s*القضية|ملف\s*القضية|رقم\s*الدعوى)",
            r"(محكمة\s+\w+)",
            r"(الدائرة\s+\w+)",
        ],
    },
    "parties": {
        "name_ar": "أطراف الدعوى",
        "patterns": [
            r"(أطراف\s*الدعوى)",
            r"(المدعي|المدعى\s*عليه|الطاعن|المطعون\s*ضده)",
            r"(الخصوم)",
        ],
    },
    "facts": {
        "name_ar": "الوقائع",
        "patterns": [
            r"(الوقائع)",
            r"(موضوع\s*الدعوى)",
            r"(ملخص\s*الدعوى)",
            r"(تتلخص\s*وقائع)",
            r"(تتحصل\s*الوقائع)",
        ],
    },
    "plaintiff_requests": {
        "name_ar": "طلبات المدعي",
        "patterns": [
            r"(طلبات\s*المدعي)",
            r"(يطلب\s*المدعي)",
            r"(التمس\s*المدعي)",
            r"(طلب\s*الحكم\s*ب)",
        ],
    },
    "defendant_defenses": {
        "name_ar": "دفوع المدعى عليه",
        "patterns": [
            r"(دفوع\s*المدعى\s*عليه)",
            r"(دفع\s*المدعى\s*عليه)",
            r"(رد\s*المدعى\s*عليه)",
            r"(جواب\s*المدعى\s*عليه)",
        ],
    },
    "reasoning": {
        "name_ar": "الأسباب والحيثيات",
        "patterns": [
            r"(الأسباب)",
            r"(حيثيات\s*الحكم)",
            r"(من\s*حيث\s*الموضوع)",
            r"(من\s*حيث\s*الشكل)",
            r"(وحيث\s*إن)",
        ],
    },
    "judgment": {
        "name_ar": "الحكم والمنطوق",
        "patterns": [
            r"(المنطوق)",
            r"(الحكم)",
            r"(حكمت\s*المحكمة)",
            r"(قررت\s*المحكمة)",
            r"(فلهذه\s*الأسباب)",
        ],
    },
    "procedures": {
        "name_ar": "الإجراءات",
        "patterns": [
            r"(الإجراءات)",
            r"(محضر\s*الجلسة)",
            r"(جلسة\s*\d)",
        ],
    },
    "exhibits": {
        "name_ar": "المستندات والمرفقات",
        "patterns": [
            r"(المستندات)",
            r"(المرفقات)",
            r"(الأدلة)",
            r"(حافظة\s*مستندات)",
        ],
    },
}


def extract_sections(text: str, pages: Optional[List[str]] = None) -> Dict[str, Section]:
    """
    Extract sections from document text.
    
    Args:
        text: Full document text
        pages: Optional list of page texts for page number tracking
        
    Returns:
        Dictionary of section_name -> Section
    """
    sections: Dict[str, Section] = {}
    
    if not text:
        return sections
    
    # Build page boundaries if pages provided
    page_boundaries: List[Tuple[int, int]] = []
    if pages:
        pos = 0
        for page_text in pages:
            start = pos
            end = pos + len(page_text or "")
            page_boundaries.append((start, end))
            pos = end + 1  # +1 for newline
    
    def get_page_for_position(pos: int) -> int:
        """Get 1-indexed page number for character position."""
        if not page_boundaries:
            return 1
        for i, (start, end) in enumerate(page_boundaries):
            if start <= pos <= end:
                return i + 1
        return len(page_boundaries)
    
    # Find all section markers
    markers: List[Tuple[str, str, int, int]] = []  # (section_name, match_text, start, end)
    
    for section_name, config in SECTION_PATTERNS.items():
        for pattern in config["patterns"]:
            for match in re.finditer(pattern, text, re.IGNORECASE):
                markers.append((section_name, match.group(0), match.start(), match.end()))
    
    # Sort markers by position
    markers.sort(key=lambda x: x[2])
    
    # Extract section content between markers
    for i, (section_name, match_text, start, end) in enumerate(markers):
        # Find end of this section (start of next marker or end of text)
        if i + 1 < len(markers):
            section_end = markers[i + 1][2]
        else:
            section_end = len(text)
        
        # Extract content
        content = text[end:section_end].strip()
        
        # Skip if content too short
        if len(content) < 20:
            continue
        
        # Get page numbers
        start_page = get_page_for_position(start)
        end_page = get_page_for_position(section_end)
        
        # Only keep first occurrence of each section type
        if section_name not in sections:
            sections[section_name] = Section(
                name=section_name,
                name_ar=SECTION_PATTERNS[section_name]["name_ar"],
                content=content[:5000],  # Cap content length
                start_page=start_page,
                end_page=end_page,
                char_start=start,
                char_end=section_end,
            )
    
    return sections


def get_section_for_query(query: str) -> Optional[str]:
    """
    Determine which section is most relevant for a query.
    
    Args:
        query: User question in Arabic
        
    Returns:
        Section name or None for general semantic search
    """
    query_lower = query.lower()
    
    # Keywords to section mapping
    keyword_map = {
        "facts": ["وقائع", "موضوع", "تفاصيل", "ماذا حدث", "ما حدث"],
        "plaintiff_requests": ["طلبات", "طلب", "المدعي", "يطلب", "التمس"],
        "defendant_defenses": ["دفوع", "دفع", "المدعى عليه", "رد", "اعتراض"],
        "judgment": ["حكم", "منطوق", "قرار", "نتيجة", "حكمت"],
        "reasoning": ["أسباب", "حيثيات", "تسبيب", "لماذا"],
        "parties": ["أطراف", "خصوم", "المدعي", "المدعى عليه"],
        "procedures": ["إجراءات", "جلسات", "محضر"],
    }
    
    for section, keywords in keyword_map.items():
        for keyword in keywords:
            if keyword in query_lower:
                return section
    
    return None


def extract_sections_from_pages(pages: List[str]) -> Dict[str, Section]:
    """
    Extract sections from a list of page texts.
    
    Args:
        pages: List of page texts
        
    Returns:
        Dictionary of section_name -> Section
    """
    full_text = "\n".join(pages)
    return extract_sections(full_text, pages)


def section_to_dict(section: Section) -> dict:
    """Convert Section to dictionary for JSON serialization."""
    return {
        "name": section.name,
        "name_ar": section.name_ar,
        "content_preview": section.content[:500] + "..." if len(section.content) > 500 else section.content,
        "content_length": len(section.content),
        "start_page": section.start_page,
        "end_page": section.end_page,
        "char_start": section.char_start,
        "char_end": section.char_end,
        "confidence": section.confidence,
    }
