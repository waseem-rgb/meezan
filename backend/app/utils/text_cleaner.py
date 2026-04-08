"""
Meezan Text Cleaner
Arabic text normalization and cleaning utilities
Handles null bytes, Unicode normalization, Arabic presentation forms, and RTL text reversal
"""

import re
import unicodedata
from typing import Optional, List

try:
    from bidi.algorithm import get_display
except Exception:  # pragma: no cover - optional dependency for Arabic visual order fixes
    get_display = None


def clean_text(text: Optional[str]) -> str:
    """
    Clean text by removing problematic characters.
    
    Operations:
    - Remove null bytes (\x00)
    - Normalize Unicode (NFKC)
    - Collapse whitespace
    - Strip leading/trailing whitespace
    
    Args:
        text: Input text to clean
        
    Returns:
        Cleaned text string
    """
    if not text:
        return ""
    
    # Remove null bytes
    text = text.replace('\x00', '')
    
    # Remove other control characters (except newlines and tabs)
    text = re.sub(r'[\x01-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    
    # Normalize Unicode (NFKC - Compatibility Decomposition, followed by Canonical Composition)
    text = unicodedata.normalize('NFKC', text)
    
    # Collapse multiple whitespace to single space (preserve newlines)
    text = re.sub(r'[^\S\n]+', ' ', text)
    
    # Collapse multiple newlines to max 2
    text = re.sub(r'\n{3,}', '\n\n', text)
    
    # Strip leading/trailing whitespace
    text = text.strip()
    
    return text


def is_arabic_char(char: str) -> bool:
    """Check if character is Arabic."""
    if not char:
        return False
    cp = ord(char)
    return (
        (0x0600 <= cp <= 0x06FF) or  # Arabic
        (0x0750 <= cp <= 0x077F) or  # Arabic Supplement
        (0x08A0 <= cp <= 0x08FF) or  # Arabic Extended-A
        (0xFB50 <= cp <= 0xFDFF) or  # Arabic Presentation Forms-A
        (0xFE70 <= cp <= 0xFEFF)     # Arabic Presentation Forms-B
    )


def get_arabic_ratio(text: str) -> float:
    """Get ratio of Arabic characters in text."""
    if not text:
        return 0.0
    letters = [c for c in text if c.isalpha()]
    if not letters:
        return 0.0
    arabic_count = sum(1 for c in letters if is_arabic_char(c))
    return arabic_count / len(letters)


def is_word_reversed(word: str) -> bool:
    """
    Detect if an Arabic word appears to be reversed.
    
    Reversed Arabic text often has:
    - Final letter forms at the beginning
    - Initial letter forms at the end
    - Common word patterns reversed
    """
    if not word or len(word) < 3:
        return False
    
    # Check for common reversed patterns
    # In proper Arabic, words typically end with certain letters more often
    # When reversed, they start with those letters
    
    # Common Arabic word endings (in logical order)
    common_endings = ['ة', 'ه', 'ي', 'ا', 'و', 'ن', 'ت', 'ك', 'م']
    # When reversed, these appear at the start
    
    # Check if word starts with typical ending letters AND ends with typical starting letters
    starts_with_ending = word[0] in common_endings if word else False
    
    # Common Arabic word beginnings
    common_starts = ['ال', 'و', 'ب', 'ف', 'ل', 'ك', 'س', 'ي', 'ن', 'ت', 'أ', 'إ', 'ا']
    ends_with_start = any(word.endswith(s) for s in common_starts) if word else False
    
    return starts_with_ending and ends_with_start


def detect_reversed_arabic(text: str) -> bool:
    """
    Detect if Arabic text appears to be reversed (word order or character order).
    
    Returns True if text appears reversed and needs fixing.
    """
    if not text:
        return False
    
    # Must have significant Arabic content
    if get_arabic_ratio(text) < 0.3:
        return False
    
    # Split into words
    words = text.split()
    if len(words) < 2:
        return False
    
    # Count reversed-looking words
    arabic_words = [w for w in words if get_arabic_ratio(w) > 0.5]
    if len(arabic_words) < 2:
        return False
    
    reversed_count = sum(1 for w in arabic_words if is_word_reversed(w))
    
    # If more than 40% of Arabic words look reversed, the text is likely reversed
    return (reversed_count / len(arabic_words)) > 0.4


def reverse_arabic_text(text: str) -> str:
    """
    Reverse Arabic text that was extracted in wrong order.
    
    This handles text where words are in reverse order (RTL extracted as LTR).
    """
    if not text:
        return ""
    
    lines = text.split('\n')
    fixed_lines = []
    
    for line in lines:
        if not line.strip():
            fixed_lines.append(line)
            continue
        
        # Check if this line needs reversal
        if get_arabic_ratio(line) > 0.3 and detect_reversed_arabic(line):
            # Reverse word order
            words = line.split()
            reversed_words = words[::-1]
            # Also reverse each word's characters if needed
            fixed_words = []
            for word in reversed_words:
                if get_arabic_ratio(word) > 0.5:
                    # Reverse the Arabic word
                    fixed_words.append(word[::-1])
                else:
                    fixed_words.append(word)
            fixed_lines.append(' '.join(fixed_words))
        else:
            fixed_lines.append(line)
    
    return '\n'.join(fixed_lines)


def has_presentation_forms(text: str) -> bool:
    """Check if text contains Arabic Presentation Forms (visual-order indicator)."""
    if not text:
        return False
    return bool(re.search(r'[\uFB50-\uFDFF\uFE70-\uFEFF]', text))


def fix_visual_order_arabic(text: str) -> str:
    """
    Fix Arabic text that was extracted in visual order instead of logical order.
    
    PDF extraction sometimes returns Arabic text in visual order (how it appears
    on screen from left to right) instead of logical order (how it should be stored).
    
    Visual order text characteristics:
    - Uses Arabic Presentation Forms (U+FB50-FDFF, U+FE70-FEFF)
    - Words appear reversed when read naturally
    - Extracted left-to-right instead of right-to-left
    """
    if not text:
        return ""
    
    # First check if text needs fixing
    if get_arabic_ratio(text) < 0.2:
        return text
    
    # Check for presentation forms BEFORE normalization (strong indicator of visual order)
    had_presentation_forms = has_presentation_forms(text)
    
    # If text has presentation forms, it's definitely visual order
    # We need to: 1) normalize forms, 2) reverse character order per word, 3) reverse word order
    if had_presentation_forms:
        # First normalize the presentation forms to standard Arabic
        text = normalize_arabic_forms(text)
        
        # Then reverse the text (it's in visual LTR order, needs to be logical RTL)
        lines = text.split('\n')
        fixed_lines = []
        
        for line in lines:
            if not line.strip():
                fixed_lines.append(line)
                continue
            
            # Split into words, reverse each Arabic word's characters, then reverse word order
            words = line.split()
            fixed_words = []
            
            for word in words:
                if get_arabic_ratio(word) > 0.5:
                    # Reverse the characters in Arabic words (visual→logical)
                    fixed_words.append(word[::-1])
                else:
                    # Keep non-Arabic words as-is
                    fixed_words.append(word)
            
            # Reverse word order (visual LTR → logical RTL reading order)
            fixed_lines.append(' '.join(fixed_words[::-1]))
        
        return '\n'.join(fixed_lines)
    
    # Check for reversed text patterns (no presentation forms but still reversed)
    if detect_reversed_arabic(text):
        return reverse_arabic_text(text)
    
    # Try bidi algorithm if available
    if get_display is not None and get_arabic_ratio(text) > 0.3:
        try:
            lines = text.splitlines()
            result = "\n".join(get_display(line) for line in lines)
            return result
        except Exception:
            pass
    
    return text


def clean_arabic(text: Optional[str]) -> str:
    """
    Clean Arabic text with additional normalization.
    
    Operations:
    - All operations from clean_text()
    - Fix reversed/visual order Arabic text (including presentation forms)
    - Normalize Arabic presentation forms (FB50-FDFF, FE70-FEFF) to standard forms
    - Remove tatweel (kashida) elongation marks
    - Normalize Arabic punctuation
    
    Args:
        text: Input Arabic text to clean
        
    Returns:
        Cleaned Arabic text string
    """
    if not text:
        return ""
    
    # Detect presentation forms early (strong indicator of visual-order text)
    text_has_presentation_forms = has_presentation_forms(text)

    # First apply general cleaning (but NOT NFKC which can mangle presentation forms)
    # Remove null bytes and control characters manually
    text = text.replace('\x00', '')
    text = re.sub(r'[\x01-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    
    # Collapse whitespace (preserve newlines)
    text = re.sub(r'[^\S\n]+', ' ', text)
    text = re.sub(r'\n{3,}', '\n\n', text)
    text = text.strip()
    
    # Remove tatweel (kashida) - Arabic elongation character
    text = text.replace('\u0640', '')
    
    # Normalize Arabic quotation marks
    text = text.replace('«', '"').replace('»', '"')
    
    # CRITICAL: Fix visual order BEFORE any other normalization
    # fix_visual_order_arabic handles presentation forms internally
    if text_has_presentation_forms or detect_reversed_arabic(text):
        text = fix_visual_order_arabic(text)
    else:
        # If no visual order issues, just normalize presentation forms
        text = normalize_arabic_forms(text)
    
    # Final Unicode normalization (NFKC) - safe now that forms are converted
    text = unicodedata.normalize('NFKC', text)
    
    return text


def normalize_arabic_forms(text: str) -> str:
    """
    Normalize Arabic presentation forms to standard Arabic characters.
    
    Arabic Presentation Forms-A (FB50-FDFF) and Forms-B (FE70-FEFF)
    contain contextual forms that should be normalized.
    """
    # Mapping of presentation forms to standard forms
    presentation_forms = {
        # Alef variants
        '\uFE8D': 'ا',  # ALEF ISOLATED
        '\uFE8E': 'ا',  # ALEF FINAL
        '\uFE81': 'آ',  # ALEF WITH MADDA ISOLATED
        '\uFE82': 'آ',  # ALEF WITH MADDA FINAL
        '\uFE83': 'أ',  # ALEF WITH HAMZA ABOVE ISOLATED
        '\uFE84': 'أ',  # ALEF WITH HAMZA ABOVE FINAL
        '\uFE87': 'إ',  # ALEF WITH HAMZA BELOW ISOLATED
        '\uFE88': 'إ',  # ALEF WITH HAMZA BELOW FINAL
        
        # Beh
        '\uFE8F': 'ب',  # BEH ISOLATED
        '\uFE90': 'ب',  # BEH FINAL
        '\uFE91': 'ب',  # BEH INITIAL
        '\uFE92': 'ب',  # BEH MEDIAL
        
        # Teh
        '\uFE95': 'ت',  # TEH ISOLATED
        '\uFE96': 'ت',  # TEH FINAL
        '\uFE97': 'ت',  # TEH INITIAL
        '\uFE98': 'ت',  # TEH MEDIAL
        
        # Theh
        '\uFE99': 'ث',  # THEH ISOLATED
        '\uFE9A': 'ث',  # THEH FINAL
        '\uFE9B': 'ث',  # THEH INITIAL
        '\uFE9C': 'ث',  # THEH MEDIAL
        
        # Jeem
        '\uFE9D': 'ج',  # JEEM ISOLATED
        '\uFE9E': 'ج',  # JEEM FINAL
        '\uFE9F': 'ج',  # JEEM INITIAL
        '\uFEA0': 'ج',  # JEEM MEDIAL
        
        # Hah
        '\uFEA1': 'ح',  # HAH ISOLATED
        '\uFEA2': 'ح',  # HAH FINAL
        '\uFEA3': 'ح',  # HAH INITIAL
        '\uFEA4': 'ح',  # HAH MEDIAL
        
        # Khah
        '\uFEA5': 'خ',  # KHAH ISOLATED
        '\uFEA6': 'خ',  # KHAH FINAL
        '\uFEA7': 'خ',  # KHAH INITIAL
        '\uFEA8': 'خ',  # KHAH MEDIAL
        
        # Dal
        '\uFEA9': 'د',  # DAL ISOLATED
        '\uFEAA': 'د',  # DAL FINAL
        
        # Thal
        '\uFEAB': 'ذ',  # THAL ISOLATED
        '\uFEAC': 'ذ',  # THAL FINAL
        
        # Reh
        '\uFEAD': 'ر',  # REH ISOLATED
        '\uFEAE': 'ر',  # REH FINAL
        
        # Zain
        '\uFEAF': 'ز',  # ZAIN ISOLATED
        '\uFEB0': 'ز',  # ZAIN FINAL
        
        # Seen
        '\uFEB1': 'س',  # SEEN ISOLATED
        '\uFEB2': 'س',  # SEEN FINAL
        '\uFEB3': 'س',  # SEEN INITIAL
        '\uFEB4': 'س',  # SEEN MEDIAL
        
        # Sheen
        '\uFEB5': 'ش',  # SHEEN ISOLATED
        '\uFEB6': 'ش',  # SHEEN FINAL
        '\uFEB7': 'ش',  # SHEEN INITIAL
        '\uFEB8': 'ش',  # SHEEN MEDIAL
        
        # Sad
        '\uFEB9': 'ص',  # SAD ISOLATED
        '\uFEBA': 'ص',  # SAD FINAL
        '\uFEBB': 'ص',  # SAD INITIAL
        '\uFEBC': 'ص',  # SAD MEDIAL
        
        # Dad
        '\uFEBD': 'ض',  # DAD ISOLATED
        '\uFEBE': 'ض',  # DAD FINAL
        '\uFEBF': 'ض',  # DAD INITIAL
        '\uFEC0': 'ض',  # DAD MEDIAL
        
        # Tah
        '\uFEC1': 'ط',  # TAH ISOLATED
        '\uFEC2': 'ط',  # TAH FINAL
        '\uFEC3': 'ط',  # TAH INITIAL
        '\uFEC4': 'ط',  # TAH MEDIAL
        
        # Zah
        '\uFEC5': 'ظ',  # ZAH ISOLATED
        '\uFEC6': 'ظ',  # ZAH FINAL
        '\uFEC7': 'ظ',  # ZAH INITIAL
        '\uFEC8': 'ظ',  # ZAH MEDIAL
        
        # Ain
        '\uFEC9': 'ع',  # AIN ISOLATED
        '\uFECA': 'ع',  # AIN FINAL
        '\uFECB': 'ع',  # AIN INITIAL
        '\uFECC': 'ع',  # AIN MEDIAL
        
        # Ghain
        '\uFECD': 'غ',  # GHAIN ISOLATED
        '\uFECE': 'غ',  # GHAIN FINAL
        '\uFECF': 'غ',  # GHAIN INITIAL
        '\uFED0': 'غ',  # GHAIN MEDIAL
        
        # Feh
        '\uFED1': 'ف',  # FEH ISOLATED
        '\uFED2': 'ف',  # FEH FINAL
        '\uFED3': 'ف',  # FEH INITIAL
        '\uFED4': 'ف',  # FEH MEDIAL
        
        # Qaf
        '\uFED5': 'ق',  # QAF ISOLATED
        '\uFED6': 'ق',  # QAF FINAL
        '\uFED7': 'ق',  # QAF INITIAL
        '\uFED8': 'ق',  # QAF MEDIAL
        
        # Kaf
        '\uFED9': 'ك',  # KAF ISOLATED
        '\uFEDA': 'ك',  # KAF FINAL
        '\uFEDB': 'ك',  # KAF INITIAL
        '\uFEDC': 'ك',  # KAF MEDIAL
        
        # Lam
        '\uFEDD': 'ل',  # LAM ISOLATED
        '\uFEDE': 'ل',  # LAM FINAL
        '\uFEDF': 'ل',  # LAM INITIAL
        '\uFEE0': 'ل',  # LAM MEDIAL
        
        # Meem
        '\uFEE1': 'م',  # MEEM ISOLATED
        '\uFEE2': 'م',  # MEEM FINAL
        '\uFEE3': 'م',  # MEEM INITIAL
        '\uFEE4': 'م',  # MEEM MEDIAL
        
        # Noon
        '\uFEE5': 'ن',  # NOON ISOLATED
        '\uFEE6': 'ن',  # NOON FINAL
        '\uFEE7': 'ن',  # NOON INITIAL
        '\uFEE8': 'ن',  # NOON MEDIAL
        
        # Heh
        '\uFEE9': 'ه',  # HEH ISOLATED
        '\uFEEA': 'ه',  # HEH FINAL
        '\uFEEB': 'ه',  # HEH INITIAL
        '\uFEEC': 'ه',  # HEH MEDIAL
        
        # Waw
        '\uFEED': 'و',  # WAW ISOLATED
        '\uFEEE': 'و',  # WAW FINAL
        
        # Yeh
        '\uFEEF': 'ى',  # ALEF MAKSURA ISOLATED
        '\uFEF0': 'ى',  # ALEF MAKSURA FINAL
        '\uFEF1': 'ي',  # YEH ISOLATED
        '\uFEF2': 'ي',  # YEH FINAL
        '\uFEF3': 'ي',  # YEH INITIAL
        '\uFEF4': 'ي',  # YEH MEDIAL
        
        # Lam-Alef ligatures
        '\uFEF5': 'لآ',  # LAM WITH ALEF WITH MADDA ISOLATED
        '\uFEF6': 'لآ',  # LAM WITH ALEF WITH MADDA FINAL
        '\uFEF7': 'لأ',  # LAM WITH ALEF WITH HAMZA ABOVE ISOLATED
        '\uFEF8': 'لأ',  # LAM WITH ALEF WITH HAMZA ABOVE FINAL
        '\uFEF9': 'لإ',  # LAM WITH ALEF WITH HAMZA BELOW ISOLATED
        '\uFEFA': 'لإ',  # LAM WITH ALEF WITH HAMZA BELOW FINAL
        '\uFEFB': 'لا',  # LAM WITH ALEF ISOLATED
        '\uFEFC': 'لا',  # LAM WITH ALEF FINAL
        
        # Teh Marbuta
        '\uFE93': 'ة',  # TEH MARBUTA ISOLATED
        '\uFE94': 'ة',  # TEH MARBUTA FINAL
        
        # Hamza
        '\uFE80': 'ء',  # HAMZA ISOLATED
    }
    
    for form, standard in presentation_forms.items():
        text = text.replace(form, standard)
    
    return text


def detect_language(text: str) -> str:
    """
    Detect primary language of text.
    
    Args:
        text: Input text
        
    Returns:
        'ar' for Arabic, 'en' for English/Latin
    """
    if not text:
        return 'ar'  # Default to Arabic
    
    # Count Arabic characters (including Arabic-Indic digits)
    arabic_pattern = re.compile(r'[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF\u0660-\u0669]')
    arabic_count = len(arabic_pattern.findall(text))
    
    # Count Latin characters
    latin_pattern = re.compile(r'[a-zA-Z]')
    latin_count = len(latin_pattern.findall(text))
    
    # Return Arabic if more Arabic chars or equal
    return 'ar' if arabic_count >= latin_count else 'en'


def has_excessive_latin(text: str, threshold: float = 0.5) -> bool:
    """
    Check if text has excessive Latin characters for Arabic validation.
    
    Args:
        text: Input text
        threshold: Ratio threshold (default 0.5 = 50%)
        
    Returns:
        True if Latin chars exceed threshold
    """
    if not text:
        return False
    
    # Remove whitespace and punctuation for counting
    clean = re.sub(r'[\s\d\W]', '', text)
    if not clean:
        return False
    
    latin_count = len(re.findall(r'[a-zA-Z]', clean))
    total_count = len(clean)
    
    return (latin_count / total_count) > threshold


def validate_arabic_response(text: str) -> bool:
    """
    Validate that a response intended as Arabic is actually Arabic.
    
    Args:
        text: Response text to validate
        
    Returns:
        True if valid Arabic response
    """
    if not text:
        return False
    
    # Must contain Arabic characters
    if not re.search(r'[\u0600-\u06FF]', text):
        return False
    
    # Should not have excessive Latin characters
    if has_excessive_latin(text, threshold=0.3):
        return False
    
    return True


def extract_section_headings(text: str) -> List[str]:
    """
    Extract Arabic section headings from judicial text.
    
    Common headings in UAE judicial documents:
    - أولاً، ثانياً، ثالثاً (First, Second, Third)
    - الوقائع (Facts)
    - طلبات المدعي (Plaintiff Requests)
    - دفوع المدعى عليه (Defendant Defenses)
    - الأسباب (Reasons)
    - الحكم / المنطوق (Judgment/Ruling)
    """
    headings = []
    
    # Ordinal patterns
    ordinal_pattern = re.compile(r'(أولاً|ثانياً|ثالثاً|رابعاً|خامساً|سادساً|سابعاً|ثامناً|تاسعاً|عاشراً)\s*[:\-–]?\s*')
    headings.extend(ordinal_pattern.findall(text))
    
    # Section headers
    section_pattern = re.compile(r'(الوقائع|طلبات|الدفوع|الأسباب|الحكم|المنطوق|حيثيات|في الموضوع|في الشكل)\s*[:\-–]?\s*')
    headings.extend(section_pattern.findall(text))
    
    return headings
