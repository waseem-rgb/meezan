"""
Meezan Language Utilities
Arabic text processing and normalization
"""

import re
import unicodedata
from typing import Optional


# Arabic diacritics (tashkeel)
ARABIC_DIACRITICS = re.compile(r'[\u064B-\u065F\u0670]')

# Arabic punctuation normalization
ARABIC_PUNCT_MAP = {
    '،': ',',
    '؛': ';',
    '؟': '?',
    '٪': '%',
    '٫': '.',
    '٬': ',',
}

# Alef variants normalization
ALEF_VARIANTS = {
    'أ': 'ا',
    'إ': 'ا',
    'آ': 'ا',
    'ٱ': 'ا',
}

# Yeh variants normalization
YEH_VARIANTS = {
    'ى': 'ي',
    'ئ': 'ي',
}

# Teh marbuta normalization
TEH_MARBUTA = {
    'ة': 'ه',
}


def remove_diacritics(text: str) -> str:
    """Remove Arabic diacritics (tashkeel) from text"""
    return ARABIC_DIACRITICS.sub('', text)


def normalize_alef(text: str) -> str:
    """Normalize Alef variants"""
    for variant, normalized in ALEF_VARIANTS.items():
        text = text.replace(variant, normalized)
    return text


def normalize_yeh(text: str) -> str:
    """Normalize Yeh variants"""
    for variant, normalized in YEH_VARIANTS.items():
        text = text.replace(variant, normalized)
    return text


def normalize_teh_marbuta(text: str) -> str:
    """Normalize Teh marbuta to Heh"""
    for variant, normalized in TEH_MARBUTA.items():
        text = text.replace(variant, normalized)
    return text


def normalize_arabic(text: str, 
                     remove_tashkeel: bool = True,
                     normalize_alef_variants: bool = True,
                     normalize_yeh_variants: bool = True,
                     normalize_teh: bool = False,  # Often want to keep ة
                     lowercase: bool = True) -> str:
    """
    Normalize Arabic text for search and comparison.
    
    Args:
        text: Input text
        remove_tashkeel: Remove diacritics
        normalize_alef_variants: Normalize أ إ آ to ا
        normalize_yeh_variants: Normalize ى to ي
        normalize_teh: Normalize ة to ه
        lowercase: Convert to lowercase (for Latin chars)
    
    Returns:
        Normalized text
    """
    if not text:
        return ""
    
    # Unicode normalization
    text = unicodedata.normalize('NFKC', text)
    
    # Remove diacritics
    if remove_tashkeel:
        text = remove_diacritics(text)
    
    # Normalize variants
    if normalize_alef_variants:
        text = normalize_alef(text)
    
    if normalize_yeh_variants:
        text = normalize_yeh(text)
    
    if normalize_teh:
        text = normalize_teh_marbuta(text)
    
    # Lowercase for Latin characters
    if lowercase:
        text = text.lower()
    
    # Normalize whitespace
    text = re.sub(r'\s+', ' ', text).strip()
    
    return text


def is_arabic(text: str) -> bool:
    """Check if text contains Arabic characters"""
    arabic_pattern = re.compile(r'[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]')
    return bool(arabic_pattern.search(text))


def detect_language(text: str) -> str:
    """
    Detect if text is primarily Arabic or English.
    
    Returns:
        'ar' for Arabic, 'en' for English/other
    """
    if not text:
        return 'en'
    
    arabic_chars = len(re.findall(r'[\u0600-\u06FF]', text))
    latin_chars = len(re.findall(r'[a-zA-Z]', text))
    
    if arabic_chars > latin_chars:
        return 'ar'
    return 'en'


def format_arabic_number(number: int) -> str:
    """Convert number to Arabic-Indic numerals"""
    arabic_numerals = '٠١٢٣٤٥٦٧٨٩'
    return ''.join(arabic_numerals[int(d)] for d in str(number))


def format_case_number_ar(case_id: str) -> str:
    """Format case ID in Arabic style"""
    # Extract numeric part
    numeric = re.search(r'\d+', case_id)
    if numeric:
        num = numeric.group()
        return f"قضية رقم {num}"
    return f"قضية {case_id}"
