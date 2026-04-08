"""
Meezan Chat API
Evidence-based responses - Arabic-first design
"""

import asyncio
import json
import re
import time
import uuid
from typing import Optional, List, Dict, Tuple
from fastapi import APIRouter, Header, HTTPException, Query, Response

from openai import OpenAI

from app.config import get_settings, get_default_language
from app.rag.schema import ChatRequest, RetrievedChunk
from app.rag.retrieve import retrieve_chunks
from app.rag.ingest import get_case_documents, get_collection, compute_dedup_stats
from app.rag.structured_schema import CHAT_OUTPUT_SCHEMA
from app.rag.prompts import get_qa_prompt
from app.utils.lang import normalize_arabic, is_arabic, detect_language
from app.utils.case_id import resolve_case_id
from app.utils.logging import log_event

router = APIRouter()
settings = get_settings()

RETRIEVAL_CACHE_TTL = 300
RESPONSE_CACHE_TTL = 600

RETRIEVAL_TIMEOUT_S = 8.0
LLM_TIMEOUT_S = 6
TOTAL_TIMEOUT_S = 8

DEFAULT_TOP_K = 8
MAX_TOP_K = 10
MAX_CONTEXT_CHARS = 12000

NOT_FOUND_AR = "غير موجود في المستندات المتاحة."
NOT_FOUND_EN = "Not found in provided documents."

_retrieval_cache: Dict[Tuple[str, str, int], Tuple[float, List[RetrievedChunk]]] = {}
_response_cache: Dict[Tuple[str, str, str], Tuple[float, dict]] = {}


def _now_ms() -> int:
    return int(time.time() * 1000)


def _normalize_question(question: str) -> str:
    base = normalize_arabic(question or "")
    return re.sub(r"\s+", " ", base.strip().lower())


def _get_language(request_lang: Optional[str], header_lang: Optional[str]) -> str:
    # DEMO_AR_ONLY: Force Arabic regardless of user preference
    if settings.demo_ar_only:
        return "ar"
    if request_lang and request_lang.lower() in ["ar", "en"]:
        return request_lang.lower()
    if header_lang and header_lang.lower() in ["ar", "en"]:
        return header_lang.lower()
    return get_default_language()


def _not_found(lang: str) -> str:
    return NOT_FOUND_AR if lang == "ar" else NOT_FOUND_EN


def _chunk_index_from_id(chunk_id: str) -> str:
    match = re.search(r"_c(\d+)$", chunk_id or "")
    if match:
        return match.group(1)
    return chunk_id or "0"


def _evidence_id_for_chunk(chunk: RetrievedChunk) -> str:
    chunk_index = _chunk_index_from_id(chunk.chunk_id)
    return f"DOC:{chunk.doc_id}|PAGE:{chunk.page_number}|CHUNK:{chunk_index}"


def _build_evidence_items(chunks: List[RetrievedChunk]) -> List[dict]:
    items = []
    total = 0
    for chunk in chunks:
        text = (chunk.text_ar or "").strip()
        if not text:
            continue
        if total + len(text) > MAX_CONTEXT_CHARS:
            text = text[: max(0, MAX_CONTEXT_CHARS - total)]
        total += len(text)
        items.append({
            "evidence_id": _evidence_id_for_chunk(chunk),
            "doc_id": chunk.doc_id,
            "page": chunk.page_number,
            "text": text,
        })
        if total >= MAX_CONTEXT_CHARS:
            break
    return items


def _build_citation_map(chunks: List[RetrievedChunk], doc_map: Dict[str, str]) -> Dict[str, dict]:
    mapping: Dict[str, dict] = {}
    for chunk in chunks:
        mapping[_evidence_id_for_chunk(chunk)] = {
            "filename": doc_map.get(chunk.doc_id, ""),
            "page": chunk.page_number,
            "chunk_id": chunk.chunk_id,
        }
    return mapping


def _build_citation_list(chunks: List[RetrievedChunk], doc_map: Dict[str, str]) -> List[dict]:
    citations = []
    for chunk in chunks:
        citations.append({
            "filename": doc_map.get(chunk.doc_id, ""),
            "page": chunk.page_number,
            "chunk_id": chunk.chunk_id,
        })
    return citations


def _missing_for_question(lang: str, question: str) -> List[dict]:
    q = (question or "").lower()
    entries = []
    if any(k in q for k in ["request", "طلبات", "claim", "مطالبة"]):
        entries.append({
            "text": "Plaintiff requests are not present in the provided documents." if lang == "en" else "طلبات المدعي غير موجودة في المستندات المتاحة.",
            "suggested_document": "Statement of claim / request section" if lang == "en" else "صحيفة الدعوى أو قسم الطلبات",
        })
    if any(k in q for k in ["defense", "دفاع", "اعتراض"]):
        entries.append({
            "text": "Defendant defenses are not present in the provided documents." if lang == "en" else "دفوع المدعى عليه غير موجودة في المستندات المتاحة.",
            "suggested_document": "Defense memorandum or objections" if lang == "en" else "مذكرة الدفاع أو الاعتراضات",
        })
    if any(k in q for k in ["date", "procedure", "تاريخ", "إجراء"]):
        entries.append({
            "text": "Procedural dates are not present in the provided documents." if lang == "en" else "التواريخ والإجراءات غير موجودة في المستندات المتاحة.",
            "suggested_document": "Hearing minutes or dated notices" if lang == "en" else "محاضر الجلسات أو الإخطارات المؤرخة",
        })
    if not entries:
        entries.append({
            "text": "Relevant evidence for this question is not present in the provided documents." if lang == "en" else "الأدلة ذات الصلة بهذا السؤال غير موجودة في المستندات المتاحة.",
            "suggested_document": "Relevant case filing or judgment" if lang == "en" else "مستندات القضية ذات الصلة أو الحكم",
        })
    return entries


def _missing_response(lang: str, question: str) -> dict:
    # Default suggested questions when answer not found
    default_suggestions_ar = ["ما هي طلبات المدعي؟", "ما هي دفوع المدعى عليه؟", "ما هو الحكم؟"]
    default_suggestions_en = ["What are the plaintiff's requests?", "What are the defendant's defenses?", "What is the ruling?"]
    
    return {
        "answer": [{"text": _not_found(lang), "citations": []}],
        "missing_evidence": _missing_for_question(lang, question),
        "confidence": "low",
        "suggested_questions": default_suggestions_ar if lang == "ar" else default_suggestions_en,
    }


def _with_meta(resp: dict, case_id: str, lang: str) -> dict:
    resp["case_id"] = case_id
    resp["language"] = lang
    return resp


def _map_english_query_to_arabic(question: str) -> str:
    q = (question or "").lower()
    if any(k in q for k in ["request", "claim", "relief"]):
        return "طلبات المدعي"
    if any(k in q for k in ["defense", "objection"]):
        return "دفوع المدعى عليه"
    if any(k in q for k in ["date", "procedure", "hearing"]):
        return "التواريخ والإجراءات"
    if any(k in q for k in ["outcome", "status", "judgment", "decision"]):
        return "النتيجة أو الوضع الحالي"
    return ""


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
                        "properties": {"translations": {"type": "array", "items": {"type": "string"}}},
                    },
                },
            },
            timeout=10,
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


def _strip_boilerplate(text: str) -> str:
    """Remove boilerplate headers from chunk text."""
    # Pattern 1: Standard format from presentation forms
    cleaned = re.sub(r"^محكمة\s+\S+\s+دائرة\s+\S+\s+رقم\s+القضية\s+\S+\s+جلسة\s*", "", text)
    # Pattern 2: Format with em-dash (from newer cases)
    cleaned = re.sub(r"^محكمة\s+\S+\s*[—–-]+\s*دائرة\s+\S+\s+رقم\s+القضية[:\s]+\S+\s*", "", cleaned)
    # Pattern 3: Start with just "رقم القضية:"
    cleaned = re.sub(r"^رقم\s+القضية[:\s]+\S+\s*موضوع\s+الدعوى[:\s]*", "", cleaned)
    return cleaned.strip()


def _get_suggested_questions(question: str, lang: str) -> List[str]:
    """Generate suggested follow-up questions based on the current question."""
    q = (question or "").lower()
    
    suggestions_ar = []
    suggestions_en = []
    
    if any(k in q for k in ["طلبات", "request", "claim", "مطالبة"]):
        suggestions_ar = ["ما هي دفوع المدعى عليه؟", "ما هو الحكم النهائي؟", "ما هي المستندات المقدمة؟"]
        suggestions_en = ["What are the defendant's defenses?", "What is the final ruling?", "What documents were submitted?"]
    elif any(k in q for k in ["دفوع", "defense", "دفاع"]):
        suggestions_ar = ["ما هي طلبات المدعي؟", "ما هو موضوع النزاع؟", "ما هي التواريخ الهامة؟"]
        suggestions_en = ["What are the plaintiff's requests?", "What is the subject of dispute?", "What are the key dates?"]
    elif any(k in q for k in ["حكم", "ruling", "قرار", "نتيجة"]):
        suggestions_ar = ["ما هي أسباب الحكم؟", "ما هي الوقائع الثابتة؟", "ما هي طلبات الأطراف؟"]
        suggestions_en = ["What are the reasons for the ruling?", "What are the verified facts?", "What are the parties' requests?"]
    else:
        suggestions_ar = ["ما هي طلبات المدعي؟", "ما هي دفوع المدعى عليه؟", "ما هو الحكم؟"]
        suggestions_en = ["What are the plaintiff's requests?", "What are the defendant's defenses?", "What is the ruling?"]
    
    return suggestions_ar if lang == "ar" else suggestions_en


def _fallback_answer_from_chunks(question: str, chunks: List[RetrievedChunk], lang: str, doc_map: Dict[str, str]) -> Optional[dict]:
    q = (question or "").lower()
    keywords = []
    if any(k in q for k in ["request", "طلبات", "claim", "مطالبة", "المدعي"]):
        keywords = ["طلبات", "طلب", "المطالب", "إلزام", "المدعي"]
    elif any(k in q for k in ["defense", "دفاع", "اعتراض", "دفوع", "المدعى عليه"]):
        keywords = ["دفوع", "دفاع", "اعتراض", "التمسك", "إنكار", "المدعى عليه"]
    elif any(k in q for k in ["date", "procedure", "تاريخ", "جلسة"]):
        keywords = ["جلسة", "تاريخ", "إجراء"]
    elif any(k in q for k in ["ruling", "حكم", "قرار", "منطوق"]):
        keywords = ["حكم", "قرار", "منطوق", "قضت", "حكمت"]

    snippets = []
    citations = []
    
    # First pass: look for keyword matches
    for chunk in chunks:
        text = (chunk.text_ar or "").strip()
        if not text:
            continue
        if keywords and not any(k in text for k in keywords):
            continue
        cleaned_text = _strip_boilerplate(text)
        if len(cleaned_text) < 20:
            continue
        snippets.append(cleaned_text[:300])
        citations.append({
            "filename": doc_map.get(chunk.doc_id, ""),
            "page": chunk.page_number,
            "chunk_id": chunk.chunk_id,
        })
        if len(snippets) >= 3:
            break

    # Second pass: if no keyword matches, use top chunks as general answer
    if not snippets:
        for chunk in chunks[:3]:
            text = (chunk.text_ar or "").strip()
            if not text:
                continue
            cleaned_text = _strip_boilerplate(text)
            if len(cleaned_text) < 20:
                continue
            snippets.append(cleaned_text[:300])
            citations.append({
                "filename": doc_map.get(chunk.doc_id, ""),
                "page": chunk.page_number,
                "chunk_id": chunk.chunk_id,
            })

    if not snippets:
        return None

    if lang == "en":
        translated = _translate_texts(snippets, "en")
        if not translated or len(translated) != len(snippets):
            return None
        snippets = translated

    items = []
    for idx, snippet in enumerate(snippets):
        cite = citations[idx] if idx < len(citations) else None
        items.append({
            "text": snippet,
            "citations": [cite] if cite else [],
        })

    return {
        "answer": items or [{"text": _not_found(lang), "citations": []}],
        "missing_evidence": [],
        "confidence": "medium",
        "suggested_questions": _get_suggested_questions(question, lang),
    }


def _language_mismatch(lang: str, text: str) -> bool:
    if not text:
        return False
    has_arabic = is_arabic(text)
    if lang == "en" and has_arabic:
        return True
    if lang == "ar" and re.search(r"[A-Za-z]", text):
        return True
    return False


async def _retrieve_with_timeout(case_id: str, norm_q: str, top_k: int) -> List[RetrievedChunk]:
    cache_key = (case_id, norm_q, top_k)
    now = time.time()
    cached = _retrieval_cache.get(cache_key)
    if cached and now - cached[0] <= RETRIEVAL_CACHE_TTL:
        return cached[1]

    chunks = await asyncio.wait_for(
        asyncio.to_thread(retrieve_chunks, query=norm_q, case_id=case_id, top_k=top_k),
        timeout=RETRIEVAL_TIMEOUT_S,
    )
    _retrieval_cache[cache_key] = (now, chunks)
    return chunks


@router.post("/chat", response_model=None)
async def chat_endpoint(
    request: ChatRequest,
    response: Response,
    debug: bool = Query(False, description="Include debug info"),
    x_role: Optional[str] = Header(None, description="User role"),
    x_lang: Optional[str] = Header(None, description="Language toggle: ar|en"),
):
    start_total = time.perf_counter()
    timings: Dict[str, float] = {"parse_ms": 0.0, "retrieval_ms": 0.0, "llm_ms": 0.0}
    debug_payload: Dict[str, object] = {}

    case_id = resolve_case_id(request.case_id or "")
    question = (request.question or request.message or "").strip()
    lang = _get_language(request.lang, x_lang)

    if not case_id:
        raise HTTPException(
            status_code=400,
            detail={
                "error_ar": "معرف القضية مطلوب",
                "error_en": "case_id is required",
                "code": "CASE_ID_REQUIRED",
            },
        )

    if not question:
        raise HTTPException(
            status_code=400,
            detail={
                "error_ar": "السؤال مطلوب",
                "error_en": "question is required",
                "code": "QUESTION_REQUIRED",
            },
        )

    docs = get_case_documents(case_id)
    if not docs:
        raise HTTPException(
            status_code=404,
            detail={
                "error_ar": "القضية غير موجودة",
                "error_en": "Case not found" if lang == "en" else "",
                "code": "CASE_NOT_FOUND",
            },
        )

    req_id = uuid.uuid4().hex[:8]
    doc_map = {doc.doc_id: doc.filename for doc in docs}
    timings["parse_ms"] = (time.perf_counter() - start_total) * 1000

    async def _chat_core() -> dict:
        norm_q = _normalize_question(question)
        cache_key = (case_id, norm_q, lang)
        now = time.time()
        cached = _response_cache.get(cache_key)
        if cached and now - cached[0] <= RESPONSE_CACHE_TTL:
            cached_resp = dict(cached[1])
            cached_resp["cached"] = True
            return _with_meta(cached_resp, case_id, lang)

        top_k = min(MAX_TOP_K, max(1, DEFAULT_TOP_K))

        try:
            t_retrieval = time.perf_counter()
            chunks = await _retrieve_with_timeout(case_id, norm_q, top_k)
            timings["retrieval_ms"] = (time.perf_counter() - t_retrieval) * 1000
        except asyncio.TimeoutError:
            chunks = []
            timings["retrieval_ms"] = (time.perf_counter() - t_retrieval) * 1000

        if not chunks and lang == "en":
            arabic_q = _map_english_query_to_arabic(question)
            if not arabic_q:
                translated = _translate_texts([question], "ar")
                arabic_q = translated[0] if translated else ""
            if arabic_q:
                try:
                    t_retrieval_fallback = time.perf_counter()
                    chunks = await _retrieve_with_timeout(case_id, _normalize_question(arabic_q), top_k)
                    timings["retrieval_ms"] = (time.perf_counter() - t_retrieval_fallback) * 1000
                except asyncio.TimeoutError:
                    chunks = []
                    timings["retrieval_ms"] = (time.perf_counter() - t_retrieval_fallback) * 1000
                log_event(
                    "chat_retrieve_fallback",
                    {"request_id": req_id, "case_id": case_id, "arabic_q": arabic_q, "chunks": len(chunks)},
                )

        if debug:
            try:
                collection = get_collection()
                data = collection.get(where={"case_id": case_id})
                chunk_count = len(data.get("ids") or [])
            except Exception:
                chunk_count = 0
            try:
                dedup_stats = compute_dedup_stats(case_id)
            except Exception:
                dedup_stats = {"raw_paragraphs": 0, "unique_paragraphs": 0}
            debug_payload.update({
                "question_language": detect_language(question),
                "doc_language": detect_language(" ".join((c.text_ar or "") for c in chunks[:3])),
                "chunk_count": chunk_count,
                "dedup_stats": dedup_stats,
                "retrieved_chunks": [
                    {
                        "chunk_id": c.chunk_id,
                        "doc_id": c.doc_id,
                        "filename": doc_map.get(c.doc_id, ""),
                        "page_number": c.page_number,
                        "score": c.score,
                        "text_preview": (c.text_ar or "")[:240],
                    }
                    for c in chunks
                ],
            })

        if not chunks:
            resp = _missing_response(lang, question)
            _response_cache[cache_key] = (now, resp)
            log_event(
                "chat_missing",
                {
                    "request_id": req_id,
                    "case_id": case_id,
                    "lang": lang,
                    "reason": "no_chunks",
                },
            )
            return _with_meta(resp, case_id, lang)

        evidence_items = _build_evidence_items(chunks)
        if not evidence_items:
            resp = _missing_response(lang, question)
            _response_cache[cache_key] = (now, resp)
            log_event(
                "chat_missing",
                {
                    "request_id": req_id,
                    "case_id": case_id,
                    "lang": lang,
                    "reason": "no_evidence_items",
                },
            )
            return _with_meta(resp, case_id, lang)

        if lang == "en":
            fallback = _fallback_answer_from_chunks(question, chunks, lang, doc_map)
            if fallback:
                _response_cache[cache_key] = (now, fallback)
                log_event(
                    "chat_fallback",
                    {"request_id": req_id, "case_id": case_id, "lang": lang, "reason": "english_fallback"},
                )
                return _with_meta(fallback, case_id, lang)

        if not settings.use_openai:
            if lang == "en":
                raise HTTPException(
                    status_code=502,
                    detail={
                        "error_ar": "خدمة الترجمة غير مفعلة",
                        "error_en": "OpenAI chat is disabled; English answers require translation",
                        "code": "OPENAI_DISABLED",
                    },
                )

            citations = _build_citation_list(chunks, doc_map)
            answer_text = (chunks[0].text_ar or "").strip() if chunks else _not_found(lang)
            resp = {
                "answer": [{"text": answer_text or _not_found(lang), "citations": citations[:3]}],
                "missing_evidence": _missing_for_question(lang, question),
                "confidence": "low",
            }
            _response_cache[cache_key] = (now, resp)
            log_event(
                "chat_missing",
                {
                    "request_id": req_id,
                    "case_id": case_id,
                    "lang": lang,
                    "reason": "openai_disabled",
                },
            )
            return _with_meta(resp, case_id, lang)

        template = get_qa_prompt(lang)
        prompt = template.replace("{{user_question}}", question).replace(
            "{{top_snippets_with_ids_and_pages}}",
            json.dumps(evidence_items, ensure_ascii=False),
        )
        if debug:
            debug_payload["prompt"] = prompt

        try:
            client = OpenAI(api_key=settings.openai_api_key, max_retries=0)
            t_llm = time.perf_counter()
            response = await asyncio.wait_for(
                asyncio.to_thread(
                    client.chat.completions.create,
                    model=settings.openai_chat_model,
                    messages=[
                        {
                            "role": "system",
                            "content": (
                            "You are a Legal Document Intelligence Engine. "
                            "Answer strictly from provided evidence and cite evidence_ids. "
                            "If insufficient, use Not found in provided documents. / غير موجود في المستندات المتاحة. "
                            "Output JSON only."
                        ),
                    },
                        {"role": "user", "content": prompt},
                    ],
                    temperature=0,
                    top_p=1,
                    max_tokens=700,
                    response_format={
                        "type": "json_schema",
                        "json_schema": {
                            "name": "ChatOutputSchema",
                            "strict": True,
                            "schema": CHAT_OUTPUT_SCHEMA,
                        },
                    },
                    timeout=LLM_TIMEOUT_S,
                ),
                timeout=LLM_TIMEOUT_S + 2,
            )
            timings["llm_ms"] = (time.perf_counter() - t_llm) * 1000
        except Exception as exc:
            timings["llm_ms"] = (time.perf_counter() - t_llm) * 1000
            log_event(
                "chat_openai_error",
                {"request_id": req_id, "case_id": case_id, "lang": lang, "error": str(exc)},
            )
            if debug:
                debug_payload["model_error"] = str(exc)
            fallback = _fallback_answer_from_chunks(question, chunks, lang, doc_map)
            resp = fallback or _missing_response(lang, question)
            return _with_meta(resp, case_id, lang)

        message = response.choices[0].message
        content = getattr(message, "content", None)
        if content:
            data = json.loads(content)
        else:
            parsed = getattr(message, "parsed", None)
            if parsed:
                data = parsed
            else:
                if debug:
                    debug_payload["parse_error"] = "OpenAI response missing JSON content"
                raise ValueError("OpenAI response missing JSON content")
        if debug:
            debug_payload["model_output"] = data
        answer_items = data.get("answer") or []
        citations_map = _build_citation_map(chunks, doc_map)
        answer = []
        for item in answer_items:
            text = (item.get("text") or "").strip()
            evidence_ids = item.get("evidence_ids") or []
            citations = [citations_map[eid] for eid in evidence_ids if eid in citations_map]
            if text and citations:
                answer.append({"text": text, "citations": citations})

        missing_evidence = data.get("missing_evidence") or []
        confidence = data.get("confidence") or "low"

        if not answer:
            fallback = _fallback_answer_from_chunks(question, chunks, lang, doc_map)
            if fallback:
                _response_cache[cache_key] = (now, fallback)
                log_event(
                    "chat_fallback",
                    {"request_id": req_id, "case_id": case_id, "lang": lang, "reason": "no_citations"},
                )
                return _with_meta(fallback, case_id, lang)
            resp = _missing_response(lang, question)
            _response_cache[cache_key] = (now, resp)
            log_event(
                "chat_missing",
                {"request_id": req_id, "case_id": case_id, "lang": lang, "reason": "no_citations"},
            )
            return _with_meta(resp, case_id, lang)

        if _language_mismatch(lang, " ".join(item["text"] for item in answer)):
            fallback = _fallback_answer_from_chunks(question, chunks, lang, doc_map)
            resp = fallback or _missing_response(lang, question)
            return _with_meta(resp, case_id, lang)

        resp = {
            "answer": answer,
            "missing_evidence": missing_evidence,
            "confidence": confidence,
            "suggested_questions": _get_suggested_questions(question, lang),
        }

        _response_cache[cache_key] = (now, resp)
        log_event(
            "chat_request",
            {
                "request_id": req_id,
                "case_id": case_id,
                "lang": lang,
                "retrieved_chunks": len(chunks),
                "citations": sum(len(item.get("citations", [])) for item in answer),
                "confidence": confidence,
                "duration_ms": _now_ms() - start_total,
            },
        )
        return _with_meta(resp, case_id, lang)

    try:
        resp = await asyncio.wait_for(_chat_core(), timeout=TOTAL_TIMEOUT_S)
    except asyncio.TimeoutError:
        resp = _with_meta(_missing_response(lang, question), case_id, lang)

    total_ms = (time.perf_counter() - start_total) * 1000
    response.headers["x-parse-time"] = f"{timings['parse_ms']:.1f}"
    response.headers["x-retrieval-time"] = f"{timings['retrieval_ms']:.1f}"
    response.headers["x-llm-time"] = f"{timings['llm_ms']:.1f}"
    response.headers["x-total-time"] = f"{total_ms:.1f}"

    if debug:
        debug_payload["timings_ms"] = {
            "parse": timings["parse_ms"],
            "retrieval": timings["retrieval_ms"],
            "llm": timings["llm_ms"],
            "total": total_ms,
        }
        resp["debug"] = debug_payload

    return resp
