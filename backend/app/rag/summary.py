"""
Case summary generation and caching
"""

import json
import os
import re
import time
from typing import Dict, Tuple, List
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError

from openai import OpenAI

from app.config import get_settings
from app.rag.retrieve import retrieve_chunks
from app.rag.prompts import get_summary_prompt
from app.rag.ingest import get_case_documents, compute_dedup_stats
from app.utils.text_cleaner import clean_arabic
from app.utils.lang import normalize_arabic
from app.utils.logging import log_event

settings = get_settings()

SUMMARY_FILENAME = "case_summary.json"
SUMMARY_VERSION = 8
LLM_TIMEOUT_S = 10

MAX_CHUNKS_PER_QUERY = 10
MAX_EVIDENCE_CHUNKS = 10
MAX_EVIDENCE_CHARS = 8000  # Increased to include more content for better extraction

NOT_FOUND_AR = "غير موجود في المستندات المتاحة."
NOT_FOUND_EN = "Not found in provided documents."

SUMMARY_OUTPUT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "language",
        "case_id",
        "case_title",
        "verified_facts",
        "plaintiff_requests",
        "defendant_defenses",
        "key_dates_procedures",
        "current_status_outcome",
        "missing_from_file",
    ],
    "properties": {
        "language": {"type": "string", "enum": ["ar", "en"]},
        "case_id": {"type": "string"},
        "case_title": {
            "type": "object",
            "additionalProperties": False,
            "required": ["text", "evidence_ids"],
            "properties": {
                "text": {"type": "string"},
                "evidence_ids": {"type": "array", "items": {"type": "string"}},
            },
        },
        "verified_facts": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["text", "evidence_ids"],
                "properties": {
                    "text": {"type": "string"},
                    "evidence_ids": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
        "plaintiff_requests": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["text", "evidence_ids"],
                "properties": {
                    "text": {"type": "string"},
                    "evidence_ids": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
        "defendant_defenses": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["text", "evidence_ids"],
                "properties": {
                    "text": {"type": "string"},
                    "evidence_ids": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
        "key_dates_procedures": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["date", "event", "evidence_ids"],
                "properties": {
                    "date": {"type": ["string", "null"]},
                    "event": {"type": "string"},
                    "evidence_ids": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
        "current_status_outcome": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["text", "evidence_ids"],
                "properties": {
                    "text": {"type": "string"},
                    "evidence_ids": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
        "missing_from_file": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["text", "why_it_matters"],
                "properties": {
                    "text": {"type": "string"},
                    "why_it_matters": {"type": "string"},
                },
            },
        },
    },
}


def _summary_path(case_id: str) -> str:
    return os.path.join(settings.cases_storage_dir, case_id, SUMMARY_FILENAME)


def load_case_summary(case_id: str) -> Dict:
    path = _summary_path(case_id)
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}



def _chunk_index_from_id(chunk_id: str) -> str:
    match = re.search(r"_c(\d+)$", chunk_id or "")
    if match:
        return match.group(1)
    return chunk_id or "0"


def _evidence_id_for_chunk(chunk) -> str:
    chunk_index = _chunk_index_from_id(chunk.chunk_id)
    return f"DOC:{chunk.doc_id}|PAGE:{chunk.page_number}|CHUNK:{chunk_index}"


def _section_queries(lang: str) -> Dict[str, List[str]]:
    if lang == "en":
        return {
            "facts": ["case facts"],
            "plaintiff_requests": ["plaintiff requests"],
            "defendant_defenses": ["defendant defenses"],
            "key_dates": ["key dates"],
            "status_outcome": ["judgment"],
        }
    return {
        "facts": ["الوقائع", "الوقايع", "ملخص الدعوى", "ملخص الدعوي"],
        "plaintiff_requests": ["طلبات المدعي", "طلبات المدعى", "الطلبات"],
        "defendant_defenses": ["دفوع المدعي عليه", "دفوع المدعى عليه", "الدفوع", "دفوع"],
        "key_dates": ["التواريخ", "جلسة", "بتاريخ"],
        "status_outcome": ["المنطوق", "الحكم", "قررت المحكمة", "الاسباب والمنطوق", "االسباب والمنطوق"],
    }


def _collect_chunks(case_id: str, lang: str) -> List:
    queries = _section_queries(lang)
    chunks_by_id: Dict[str, object] = {}
    total_chars = 0

    combined_query = " ".join(q for qs in queries.values() for q in qs if q)
    retrieved = retrieve_chunks(query=combined_query, case_id=case_id, top_k=MAX_EVIDENCE_CHUNKS)
    for chunk in retrieved:
        if chunk.chunk_id in chunks_by_id:
            continue
        text = (chunk.text_ar or "").strip()
        if not text:
            continue
        chunks_by_id[chunk.chunk_id] = chunk
        total_chars += len(text)
        if len(chunks_by_id) >= MAX_EVIDENCE_CHUNKS or total_chars >= MAX_EVIDENCE_CHARS:
            break

    return list(chunks_by_id.values())


def _build_evidence_items(chunks: List, doc_map: Dict[str, str]) -> List[dict]:
    items = []
    total = 0
    for chunk in chunks:
        text = (chunk.text_ar or "").strip()
        if not text:
            continue
        if total + len(text) > MAX_EVIDENCE_CHARS:
            text = text[: max(0, MAX_EVIDENCE_CHARS - total)]
        total += len(text)
        evidence_id = _evidence_id_for_chunk(chunk)
        items.append({
            "evidence_id": evidence_id,
            "doc_id": chunk.doc_id,
            "filename": doc_map.get(chunk.doc_id, ""),
            "page": chunk.page_number,
            "text": text,
        })
        if total >= MAX_EVIDENCE_CHARS:
            break
    return items


def _citation_from_chunk(chunk, doc_map: Dict[str, str]) -> dict:
    return {
        "filename": doc_map.get(chunk.doc_id, ""),
        "page": chunk.page_number,
        "chunk_id": chunk.chunk_id,
    }


def _citation_map(chunks: List, doc_map: Dict[str, str]) -> Dict[str, dict]:
    mapping: Dict[str, dict] = {}
    for chunk in chunks:
        mapping[_evidence_id_for_chunk(chunk)] = _citation_from_chunk(chunk, doc_map)
    return mapping


def _not_found(lang: str) -> str:
    return NOT_FOUND_AR if lang == "ar" else NOT_FOUND_EN


def _missing_entry(text: str, why_it_matters: str) -> dict:
    return {"text": text, "why_it_matters": why_it_matters, "citations": []}


def _missing_map(lang: str) -> Dict[str, dict]:
    if lang == "en":
        return {
            "verified_facts": {
                "text": "Verified facts not found in provided documents.",
                "why": "Facts are required to understand the dispute and context.",
            },
            "plaintiff_requests": {
                "text": "Plaintiff requests not found in provided documents.",
                "why": "Requests define the relief sought by the plaintiff.",
            },
            "defendant_defenses": {
                "text": "Defendant defenses not found in provided documents.",
                "why": "Defenses determine the disputed issues and objections.",
            },
            "key_dates_procedures": {
                "text": "Key dates and procedures not found in provided documents.",
                "why": "Procedural dates show the case timeline and actions taken.",
            },
            "current_status_outcome": {
                "text": "Outcome or current status not found in provided documents.",
                "why": "Outcome indicates the current stage or decision status.",
            },
        }
    return {
        "verified_facts": {
            "text": "الوقائع غير موجودة في المستندات المتاحة.",
            "why": "الوقائع مطلوبة لفهم النزاع والسياق.",
        },
        "plaintiff_requests": {
            "text": "طلبات المدعي غير موجودة في المستندات المتاحة.",
            "why": "الطلبات توضح ما يطلبه المدعي من المحكمة.",
        },
        "defendant_defenses": {
            "text": "دفوع المدعى عليه غير موجودة في المستندات المتاحة.",
            "why": "الدفوع تحدد نقاط النزاع والاعتراضات.",
        },
        "key_dates_procedures": {
            "text": "التواريخ والإجراءات غير موجودة في المستندات المتاحة.",
            "why": "التواريخ توضح تسلسل الإجراءات في القضية.",
        },
        "current_status_outcome": {
            "text": "النتيجة أو الوضع الحالي غير موجود في المستندات المتاحة.",
            "why": "النتيجة توضح المرحلة أو الحكم الصادر إن وجد.",
        },
    }


def _filter_items(items: List[dict], citations_map: Dict[str, dict], limit: int) -> List[dict]:
    cleaned = []
    for item in items:
        text = (item.get("text") or "").strip()
        evidence_ids = item.get("evidence_ids") or []
        citations = [citations_map[eid] for eid in evidence_ids if eid in citations_map]
        if text and citations:
            cleaned.append({"text": text, "citations": citations})
        if len(cleaned) >= limit:
            break
    return cleaned


def _filter_dates(items: List[dict], citations_map: Dict[str, dict], limit: int) -> List[dict]:
    cleaned = []
    for item in items:
        date = item.get("date")
        event = (item.get("event") or "").strip()
        evidence_ids = item.get("evidence_ids") or []
        citations = [citations_map[eid] for eid in evidence_ids if eid in citations_map]
        if event and citations:
            cleaned.append({"date": date, "event": event, "citations": citations})
        if len(cleaned) >= limit:
            break
    return cleaned


def _build_summary_output(case_id: str, lang: str, data: dict, chunks: List, docs: List) -> dict:
    doc_map = {d.doc_id: d.filename for d in docs}
    citations_map = _citation_map(chunks, doc_map)
    missing_sections: List[str] = []

    title_obj = data.get("case_title") or {}
    title_text = (title_obj.get("text") or "").strip()
    title_citations = [citations_map[eid] for eid in (title_obj.get("evidence_ids") or []) if eid in citations_map]
    if not title_text or not title_citations:
        title_text = _not_found(lang)
        title_citations = []

    verified_facts = _filter_items(data.get("verified_facts") or [], citations_map, limit=8)
    if not verified_facts:
        missing_sections.append("verified_facts")
        verified_facts = [{"text": _not_found(lang), "citations": []}]

    plaintiff_requests = _filter_items(data.get("plaintiff_requests") or [], citations_map, limit=8)
    if not plaintiff_requests:
        missing_sections.append("plaintiff_requests")
        plaintiff_requests = [{"text": _not_found(lang), "citations": []}]

    defendant_defenses = _filter_items(data.get("defendant_defenses") or [], citations_map, limit=8)
    if not defendant_defenses:
        missing_sections.append("defendant_defenses")
        defendant_defenses = [{"text": _not_found(lang), "citations": []}]

    key_dates = _filter_dates(data.get("key_dates_procedures") or [], citations_map, limit=8)
    if not key_dates:
        missing_sections.append("key_dates_procedures")
        key_dates = [{
            "date": "Not found" if lang == "en" else "غير موجود",
            "event": _not_found(lang),
            "citations": [],
        }]

    status_outcome = _filter_items(data.get("current_status_outcome") or [], citations_map, limit=4)
    if not status_outcome:
        missing_sections.append("current_status_outcome")
        status_outcome = [{"text": _not_found(lang), "citations": []}]

    evidence_list = []
    for doc in docs:
        pages = list(range(1, (doc.page_count or 0) + 1))
        evidence_list.append({
            "doc_id": doc.doc_id,
            "filename": doc.filename,
            "pages": pages,
            "notes": "",
        })

    missing_from_file = []
    for item in (data.get("missing_from_file") or []):
        text = (item.get("text") or "").strip()
        why = (item.get("why_it_matters") or "").strip()
        if text and why:
            missing_from_file.append({"text": text, "why_it_matters": why, "citations": []})

    mapping = _missing_map(lang)
    for section in missing_sections:
        entry = mapping.get(section)
        if entry:
            missing_from_file.append(_missing_entry(entry["text"], entry["why"]))

    output = {
        "case_id": case_id,
        "language": lang,
        "case_title": {"text": title_text, "citations": title_citations},
        "verified_facts": verified_facts,
        "plaintiff_requests": plaintiff_requests,
        "defendant_defenses": defendant_defenses,
        "key_dates_procedures": key_dates,
        "evidence_list": evidence_list,
        "current_status_outcome": status_outcome,
        "missing_from_file": missing_from_file,
    }

    if lang == "ar":
        output["case_title"]["text"] = clean_arabic(output["case_title"]["text"])

    return output


def _has_any_citations(summary: dict) -> bool:
    sections = [
        summary.get("verified_facts") or [],
        summary.get("plaintiff_requests") or [],
        summary.get("defendant_defenses") or [],
        summary.get("key_dates_procedures") or [],
        summary.get("current_status_outcome") or [],
    ]
    for items in sections:
        for item in items:
            if item.get("citations"):
                return True
    return False


def _translate_texts(texts: List[str], target_lang: str) -> List[str]:
    if not settings.use_openai:
        return []
    if not texts:
        return []
    prompt = (
        "<TARGET_LANG>\n"
        f"{target_lang}\n"
        "</TARGET_LANG>\n\n"
        "<TEXTS>\n"
        f"{json.dumps(texts, ensure_ascii=False)}\n"
        "</TEXTS>\n\n"
        "Return JSON with translations in the same order."
    )
    try:
        client = OpenAI(api_key=settings.openai_api_key, max_retries=0)
        response = client.chat.completions.create(
            model=settings.openai_chat_model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a translation engine. "
                        "Translate only, do not summarize. "
                        "Preserve names, numbers, and legal terms. "
                        "Output JSON only."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0,
            top_p=1,
            max_tokens=800,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "TranslationSchema",
                    "strict": True,
                    "schema": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["translations"],
                        "properties": {
                            "translations": {"type": "array", "items": {"type": "string"}},
                        },
                    },
                },
            },
            timeout=12,
        )
        message = response.choices[0].message
        content = getattr(message, "content", None)
        if content:
            data = json.loads(content)
        else:
            parsed = getattr(message, "parsed", None)
            data = parsed if parsed else {}
        translations = data.get("translations") or []
        return translations if len(translations) == len(texts) else []
    except Exception:
        return []


def _shorten_text(text: str, limit: int = 180) -> str:
    cleaned = re.sub(r"\s+", " ", text or "").strip()
    if len(cleaned) <= limit:
        return cleaned
    cut = cleaned[:limit]
    last_break = max(cut.rfind("،"), cut.rfind("."), cut.rfind("؛"))
    if last_break > 60:
        return cut[: last_break + 1]
    return cut


def _extract_section_content(text: str, keywords: List[str]) -> str:
    """Extract content for a specific section from text containing multiple sections."""
    import re
    
    # Find where any keyword appears
    keyword_positions = []
    for kw in keywords:
        pos = text.find(kw)
        if pos >= 0:
            keyword_positions.append((pos, kw))
    
    if not keyword_positions:
        return ""
    
    # Use first keyword found
    keyword_positions.sort(key=lambda x: x[0])
    start_pos, found_kw = keyword_positions[0]
    
    # Start from after the keyword
    content_start = start_pos + len(found_kw)
    
    # Find end: next section marker or end of text
    section_markers = [
        "طلبات المدعي", "دفوع المدعى عليه", "الوقائع", "الأسباب", "المنطوق", 
        "الحكم", "محكمة افتراضية", "جلسة", "في الموضوع", "في الشكل",
        "أولاً", "ثانياً", "ثالثاً", "رابعاً"
    ]
    
    remaining = text[content_start:]
    end_pos = len(remaining)
    
    for marker in section_markers:
        if marker == found_kw:
            continue
        idx = remaining.find(marker)
        if idx > 0 and idx < end_pos:
            end_pos = idx
    
    extracted = remaining[:end_pos].strip()
    
    # Clean up: remove leading punctuation
    extracted = re.sub(r'^[:\-–\s،\.]+', '', extracted)
    
    return extracted if len(extracted) > 10 else ""


def _select_by_keywords(chunks: List, keywords: List[str], citations_map: Dict[str, dict], limit: int) -> List[dict]:
    items = []
    seen = set()
    for chunk in chunks:
        text = (chunk.text_ar or "").strip()
        if not text:
            continue
        if not any(k in text for k in keywords):
            continue
        
        # Extract only the relevant section content, not the whole chunk
        extracted = _extract_section_content(text, keywords)
        if not extracted:
            continue
            
        norm = normalize_arabic(clean_arabic(extracted))
        if norm in seen:
            continue
        seen.add(norm)
        evidence_id = _evidence_id_for_chunk(chunk)
        citation = citations_map.get(evidence_id)
        if citation:
            items.append({"text": _shorten_text(extracted), "citations": [citation]})
        if len(items) >= limit:
            break
    return items


def _is_boilerplate(text: str) -> bool:
    """Check if text is a boilerplate header that should be filtered."""
    boilerplate_patterns = [
        r"^محكمة\s+\w+\s+دائرة\s+\w+\s+رقم\s+القضية",
        r"^دائرة\s+\w+\s+محكمة",
        r"^رقم\s+القضية\s+افتراضي",
    ]
    for pattern in boilerplate_patterns:
        if re.search(pattern, text.strip()):
            return True
    return False


def _extract_case_title(chunks: List, citations_map: dict) -> dict:
    """Extract case title from chunks using keywords."""
    title_keywords = ["ملف القضية", "موضوع الدعوى", "موضوع النزاع", "عنوان القضية"]
    
    for chunk in chunks:
        text = (chunk.text_ar or "").strip()
        for kw in title_keywords:
            if kw in text:
                # Find content after the keyword
                idx = text.find(kw)
                after = text[idx + len(kw):].strip()
                # Take first meaningful phrase (up to 100 chars or first period)
                after = re.sub(r"^\s*[:：\-–—]\s*", "", after)
                match = re.match(r"([^.،؛\n]{5,100})", after)
                if match:
                    title = match.group(1).strip()
                    # Filter out boilerplate
                    if not _is_boilerplate(title) and len(title) > 5:
                        evidence_id = _evidence_id_for_chunk(chunk)
                        citation = citations_map.get(evidence_id)
                        return {"text": title, "citations": [citation] if citation else []}
    
    # Fallback: look for "إلغاء" or "طعن" patterns in first chunks
    for chunk in chunks[:5]:
        text = (chunk.text_ar or "").strip()
        match = re.search(r"(إلغاء\s+[^.،\n]{3,50}|طعن\s+[^.،\n]{3,50}|مطالبة\s+[^.،\n]{3,50}|نزاع\s+[^.،\n]{3,50})", text)
        if match:
            evidence_id = _evidence_id_for_chunk(chunk)
            citation = citations_map.get(evidence_id)
            return {"text": match.group(1).strip(), "citations": [citation] if citation else []}
    
    return {"text": "", "citations": []}


def _fallback_from_chunks(case_id: str, lang: str, chunks: List, docs: List) -> dict:
    doc_map = {d.doc_id: d.filename for d in docs}
    citations_map = _citation_map(chunks, doc_map)
    seen = set()

    # Extract case title first
    case_title = _extract_case_title(chunks, citations_map)
    if not case_title["text"]:
        case_title = {"text": _not_found(lang), "citations": []}

    facts = []
    for chunk in chunks[:8]:
        text = (chunk.text_ar or "").strip()
        if not text:
            continue
        # Remove boilerplate prefix from text (don't skip, just clean)
        cleaned = re.sub(r"^محكمة\s+\S+\s+دائرة\s+\S+\s+رقم\s+القضية\s+\S+\s+جلسة\s*", "", text)
        cleaned = cleaned.strip()
        if len(cleaned) < 20:
            continue
        norm = normalize_arabic(clean_arabic(cleaned))
        if norm in seen:
            continue
        seen.add(norm)
        evidence_id = _evidence_id_for_chunk(chunk)
        citation = citations_map.get(evidence_id)
        if citation:
            facts.append({"text": _shorten_text(cleaned), "citations": [citation]})
    if not facts:
        facts = [{"text": _not_found(lang), "citations": []}]

    plaintiff_requests = _select_by_keywords(
        chunks,
        ["طلبات المدعي", "طلبات المدعى", "طلبات المدعية", "الطلبات"],
        citations_map,
        limit=6,
    ) or [{"text": _not_found(lang), "citations": []}]

    defendant_defenses = _select_by_keywords(
        chunks,
        ["دفوع المدعي عليه", "دفوع المدعى عليه", "دفوع المدعى عليها", "الدفوع", "دفوع"],
        citations_map,
        limit=6,
    ) or [{"text": _not_found(lang), "citations": []}]

    key_dates = _select_by_keywords(
        chunks,
        ["جلسة", "تاريخ", "بتاريخ", "التواريخ"],
        citations_map,
        limit=6,
    )
    if key_dates:
        key_dates = [
            {"date": None, "event": item["text"], "citations": item.get("citations", [])}
            for item in key_dates
        ]
    else:
        key_dates = [{
            "date": "Not found" if lang == "en" else "غير موجود",
            "event": _not_found(lang),
            "citations": [],
        }]

    status_outcome = _select_by_keywords(
        chunks,
        ["الحكم", "النتيجة", "المنطوق", "قرار"],
        citations_map,
        limit=3,
    ) or [{"text": _not_found(lang), "citations": []}]

    evidence_list = []
    for doc in docs:
        pages = list(range(1, (doc.page_count or 0) + 1))
        evidence_list.append({
            "doc_id": doc.doc_id,
            "filename": doc.filename,
            "pages": pages,
            "notes": "",
        })

    missing_sections = []
    if plaintiff_requests and plaintiff_requests[0]["text"] == _not_found(lang):
        missing_sections.append("plaintiff_requests")
    if defendant_defenses and defendant_defenses[0]["text"] == _not_found(lang):
        missing_sections.append("defendant_defenses")
    if key_dates and key_dates[0].get("event") == _not_found(lang):
        missing_sections.append("key_dates_procedures")
    if status_outcome and status_outcome[0]["text"] == _not_found(lang):
        missing_sections.append("current_status_outcome")

    missing_from_file = []
    mapping = _missing_map(lang)
    for section in missing_sections:
        entry = mapping.get(section)
        if entry:
            missing_from_file.append(_missing_entry(entry["text"], entry["why"]))

    output = {
        "case_id": case_id,
        "language": lang,
        "case_title": case_title,
        "verified_facts": facts,
        "plaintiff_requests": plaintiff_requests,
        "defendant_defenses": defendant_defenses,
        "key_dates_procedures": key_dates,
        "evidence_list": evidence_list,
        "current_status_outcome": status_outcome,
        "missing_from_file": missing_from_file,
    }

    if lang == "en":
        # Avoid returning Arabic if translation fails
        sections = [
            "verified_facts",
            "plaintiff_requests",
            "defendant_defenses",
            "current_status_outcome",
        ]
        for section in sections:
            texts = [item["text"] for item in output.get(section, [])]
            translated = _translate_texts(texts, "en")
            if translated and len(translated) == len(texts):
                for idx, item in enumerate(output.get(section, [])):
                    item["text"] = translated[idx]
            else:
                output[section] = [{"text": _not_found("en"), "citations": []}]
        date_events = [item.get("event") for item in output.get("key_dates_procedures", [])]
        translated_events = _translate_texts(date_events, "en")
        if translated_events and len(translated_events) == len(date_events):
            for idx, item in enumerate(output.get("key_dates_procedures", [])):
                item["event"] = translated_events[idx]
        else:
            output["key_dates_procedures"] = [{
                "date": "Not found",
                "event": _not_found("en"),
                "citations": [],
            }]
        output["case_title"]["text"] = _not_found("en")

    return output


def _empty_summary(case_id: str, lang: str, docs: List) -> dict:
    evidence_list = []
    for doc in docs:
        pages = list(range(1, (doc.page_count or 0) + 1))
        evidence_list.append({
            "doc_id": doc.doc_id,
            "filename": doc.filename,
            "pages": pages,
            "notes": "",
        })

    mapping = _missing_map(lang)
    missing_from_file = [
        _missing_entry(entry["text"], entry["why"])
        for entry in mapping.values()
    ]

    return {
        "case_id": case_id,
        "language": lang,
        "case_title": {"text": _not_found(lang), "citations": []},
        "verified_facts": [{"text": _not_found(lang), "citations": []}],
        "plaintiff_requests": [{"text": _not_found(lang), "citations": []}],
        "defendant_defenses": [{"text": _not_found(lang), "citations": []}],
        "key_dates_procedures": [{
            "date": "Not found" if lang == "en" else "غير موجود",
            "event": _not_found(lang),
            "citations": [],
        }],
        "evidence_list": evidence_list,
        "current_status_outcome": [{"text": _not_found(lang), "citations": []}],
        "missing_from_file": missing_from_file,
    }


def _call_openai_summary(case_id: str, lang: str, evidence_items: list, return_debug: bool = False):
    template = get_summary_prompt(lang)
    prompt = template.replace("{{top_snippets_with_ids_and_pages}}", json.dumps(evidence_items, ensure_ascii=False))

    client = OpenAI(api_key=settings.openai_api_key, max_retries=0)

    def _call_openai():
        return client.chat.completions.create(
            model=settings.openai_chat_model,
            messages=[
                {
                    "role": "system",
                    "content": (
                        "You are a Legal Document Intelligence Engine. "
                        "Extract only what exists in the evidence. "
                        "Never infer or fabricate. Output JSON only."
                    ),
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0,
            top_p=1,
            max_tokens=1200,
            response_format={
                "type": "json_schema",
                "json_schema": {
                    "name": "SummaryOutputSchema",
                    "strict": True,
                    "schema": SUMMARY_OUTPUT_SCHEMA,
                },
            },
            timeout=LLM_TIMEOUT_S,
        )

    with ThreadPoolExecutor(max_workers=1) as executor:
        future = executor.submit(_call_openai)
        response = future.result(timeout=LLM_TIMEOUT_S + 2)

    message = response.choices[0].message
    content = getattr(message, "content", None)
    if content:
        data = json.loads(content)
        return (data, prompt, content) if return_debug else data
    parsed = getattr(message, "parsed", None)
    if parsed:
        return (parsed, prompt, parsed) if return_debug else parsed
    raise ValueError("OpenAI response missing JSON content")


def generate_case_summary(case_id: str, lang: str, use_openai: bool = True, return_debug: bool = False):
    docs = get_case_documents(case_id)
    doc_map = {d.doc_id: d.filename for d in docs}

    t_retrieval = time.perf_counter()
    # Use Arabic queries for retrieval (documents are Arabic); avoids duplicate queries and improves latency
    chunks_ar = _collect_chunks(case_id, "ar")
    combined_chunks = {c.chunk_id: c for c in chunks_ar}
    chunks = list(combined_chunks.values())

    evidence_items = _build_evidence_items(chunks, doc_map)
    retrieval_ms = (time.perf_counter() - t_retrieval) * 1000

    debug_info = {
        "case_id": case_id,
        "language": lang,
        "chunks": len(chunks),
        "evidence_items": len(evidence_items),
        "retrieval_ms": retrieval_ms,
        "retrieved_chunks": [
            {
                "chunk_id": c.chunk_id,
                "doc_id": c.doc_id,
                "page_number": c.page_number,
                "score": c.score,
                "text_preview": (c.text_ar or "")[:240],
            }
            for c in chunks
        ],
    }
    if return_debug:
        debug_info["section_queries"] = _section_queries(lang)
        try:
            debug_info["dedup_stats"] = compute_dedup_stats(case_id)
        except Exception:
            debug_info["dedup_stats"] = {"raw_paragraphs": 0, "unique_paragraphs": 0}

    log_event(
        "summary_retrieval",
        {
            "case_id": case_id,
            "lang": lang,
            "chunks": len(chunks),
            "evidence_items": len(evidence_items),
        },
    )

    if not evidence_items:
        summary = _fallback_from_chunks(case_id, lang, chunks, docs)
        return (summary, debug_info) if return_debug else summary

    if not (use_openai and settings.use_openai):
        summary = _fallback_from_chunks(case_id, lang, chunks, docs)
        return (summary, debug_info) if return_debug else summary

    try:
        t_llm = time.perf_counter()
        result = _call_openai_summary(case_id, lang, evidence_items, return_debug=return_debug)
        debug_info["llm_ms"] = (time.perf_counter() - t_llm) * 1000
        if return_debug:
            data, prompt, raw_output = result
            debug_info["prompt"] = prompt
            debug_info["model_output"] = raw_output
        else:
            data = result
        summary = _build_summary_output(case_id, lang, data, chunks, docs)

        if not _has_any_citations(summary):
            summary = _fallback_from_chunks(case_id, lang, chunks, docs)

        return (summary, debug_info) if return_debug else summary
    except (FutureTimeoutError, Exception) as exc:
        log_event("summary_openai_error", {"case_id": case_id, "lang": lang, "error": str(exc)})
        debug_info["model_error"] = str(exc)
        summary = _fallback_from_chunks(case_id, lang, chunks, docs)
        return (summary, debug_info) if return_debug else summary


def _is_valid_summary(cached: Dict, lang: str) -> bool:
    if not cached:
        return False
    if cached.get("version") != SUMMARY_VERSION:
        return False
    key = "summary_structured_ar" if lang == "ar" else "summary_structured_en"
    return bool(cached.get(key))


def save_case_summary(case_id: str, summary_ar: dict | None, summary_en: dict | None, cached: dict | None = None) -> None:
    path = _summary_path(case_id)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    payload = cached.copy() if cached else {}
    payload["version"] = SUMMARY_VERSION
    if summary_ar is not None:
        payload["summary_structured_ar"] = summary_ar
    if summary_en is not None:
        payload["summary_structured_en"] = summary_en
    payload["updated_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def get_or_create_summary(case_id: str, lang: str, force_refresh: bool = False, use_openai: bool = True) -> Dict:
    cached = load_case_summary(case_id)
    key = "summary_structured_ar" if lang == "ar" else "summary_structured_en"
    if not force_refresh and _is_valid_summary(cached, lang):
        cached["cached"] = True
        return cached

    summary = generate_case_summary(case_id, lang, use_openai=use_openai)
    summary_ar = summary if lang == "ar" else None
    summary_en = summary if lang == "en" else None
    save_case_summary(case_id, summary_ar, summary_en, cached=cached)
    cached = load_case_summary(case_id)
    return {
        **cached,
        "cached": False,
        "version": SUMMARY_VERSION,
        key: summary,
    }
