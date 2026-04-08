"""
Meezan Cases API
Case search and detail endpoints
Arabic-First Language Design
"""

from typing import Optional
import time
import re
import uuid
from fastapi import APIRouter, HTTPException, Query, Header, Response
from pydantic import BaseModel

from app.config import DEFAULT_LANGUAGE, get_settings
from app.rag.ingest import get_case_documents, get_all_case_ids, get_collection
from app.rag.retrieve import search_cases, retrieve_chunks
from app.rag.summary import get_or_create_summary, generate_case_summary, save_case_summary, load_case_summary
from app.utils.logging import log_event
from app.utils.text_cleaner import detect_language
from app.utils.case_id import resolve_case_id

router = APIRouter()
settings = get_settings()


class SummaryRequest(BaseModel):
    lang: Optional[str] = None
    refresh: Optional[bool] = None


def get_language(x_lang: Optional[str], x_language: Optional[str], q_lang: Optional[str]) -> str:
    # DEMO_AR_ONLY: Force Arabic regardless of user preference
    if settings.demo_ar_only:
        return "ar"
    if q_lang and q_lang in ["ar", "en"]:
        return q_lang
    if x_lang and x_lang in ["ar", "en"]:
        return x_lang
    if x_language and x_language in ["ar", "en"]:
        return x_language
    return DEFAULT_LANGUAGE


def _normalize_query_mode(mode: str) -> str:
    mode = (mode or "").lower()
    if mode in ("case_no", "auto", "exact"):
        return "exact"
    if mode in ("keyword", "partial"):
        return "partial"
    return "exact"


def _case_suffix(case_id: str) -> str:
    return case_id.split("-")[-1] if "-" in case_id else case_id


def _build_case_item(case_id: str, language: str) -> dict:
    docs = get_case_documents(case_id)
    case_item = {
        "case_id": case_id,
        "case_number_ar": f"قضية رقم {_case_suffix(case_id)}",
        "document_count": len(docs),
    }
    if language == "en":
        case_item["case_number_en"] = f"Case No. {_case_suffix(case_id)}"
    else:
        case_item["case_number_en"] = ""
    return case_item


@router.get("/cases")
async def list_cases(
    query: Optional[str] = Query(None, alias="q", description="Search query"),
    limit: int = Query(20, ge=1, le=100),
    mode: str = Query("exact", description="exact|partial"),
    lang: Optional[str] = Query(None, description="Language: ar|en"),
    x_lang: Optional[str] = Header(None, description="Language toggle: ar|en"),
    x_language: Optional[str] = Header(None, description="Language toggle: ar|en"),
):
    """
    List all cases or search cases by query.
    Arabic-First: Arabic fields always populated, English only if lang=en
    """
    language = get_language(x_lang, x_language, lang)
    normalized_mode = _normalize_query_mode(mode)

    if query:
        normalized_query = query.strip().lower()
        is_digits = normalized_query.isdigit()
        numeric_exact = is_digits and len(normalized_query) >= 3 and normalized_mode == "exact"

        all_case_ids = get_all_case_ids()
        matched_ids = []
        seen = set()

        if numeric_exact:
            for case_id in all_case_ids:
                suffix_digits = re.sub(r"\D", "", _case_suffix(case_id))
                if suffix_digits == normalized_query:
                    matched_ids.append(case_id)
        elif normalized_mode == "exact":
            for case_id in all_case_ids:
                suffix = _case_suffix(case_id).lower()
                if normalized_query == case_id.lower() or normalized_query == suffix:
                    matched_ids.append(case_id)
        else:
            for case_id in all_case_ids:
                suffix = _case_suffix(case_id).lower()
                if normalized_query in case_id.lower() or normalized_query in suffix:
                    matched_ids.append(case_id)

            semantic_results = search_cases(query, limit=limit)
            for item in semantic_results:
                case_id = item.get("case_id")
                if not case_id or case_id in seen:
                    continue
                seen.add(case_id)
                matched_ids.append(case_id)

        combined_ids = []
        for case_id in matched_ids:
            if case_id in seen:
                continue
            seen.add(case_id)
            combined_ids.append(case_id)

        cases = [_build_case_item(case_id, language) for case_id in combined_ids[:limit]]

        return {
            "cases": cases,
            "total": len(cases),
            "query": query,
            "mode": normalized_mode,
            "language": language,
        }

    case_ids = get_all_case_ids()
    cases = [_build_case_item(case_id, language) for case_id in case_ids[:limit]]

    return {
        "cases": cases,
        "total": len(case_ids),
        "language": language,
    }


@router.get("/cases/search")
async def search_cases_endpoint(
    query: Optional[str] = Query(None, alias="q", description="Search query"),
    mode: str = Query("exact", description="exact|partial"),
    limit: int = Query(20, ge=1, le=100),
    lang: Optional[str] = Query(None, description="Language: ar|en"),
    x_lang: Optional[str] = Header(None, description="Language toggle: ar|en"),
    x_language: Optional[str] = Header(None, description="Language toggle: ar|en"),
):
    language = get_language(x_lang, x_language, lang)
    normalized_mode = _normalize_query_mode(mode)
    if not query:
        return {"cases": [], "total": 0, "query": "", "language": language}

    normalized_query = query.strip().lower()
    is_digits = normalized_query.isdigit()
    numeric_exact = is_digits and len(normalized_query) >= 3 and normalized_mode == "exact"

    all_case_ids = get_all_case_ids()
    matched_ids = []
    seen = set()

    if numeric_exact:
        for case_id in all_case_ids:
            suffix_digits = re.sub(r"\D", "", _case_suffix(case_id))
            if suffix_digits == normalized_query:
                matched_ids.append(case_id)
    elif normalized_mode == "exact":
        for case_id in all_case_ids:
            suffix = _case_suffix(case_id).lower()
            if normalized_query == case_id.lower() or normalized_query == suffix:
                matched_ids.append(case_id)
    else:
        for case_id in all_case_ids:
            suffix = _case_suffix(case_id).lower()
            if normalized_query in case_id.lower() or normalized_query in suffix:
                matched_ids.append(case_id)
        semantic_results = search_cases(query, limit=limit)
        for item in semantic_results:
            case_id = item.get("case_id")
            if not case_id or case_id in seen:
                continue
            seen.add(case_id)
            matched_ids.append(case_id)

    cases = [_build_case_item(case_id, language) for case_id in matched_ids[:limit]]

    return {
        "cases": cases,
        "total": len(cases),
        "query": query,
        "mode": normalized_mode,
        "language": language,
    }


@router.get("/cases/{case_id}")
async def get_case(
    case_id: str,
    lang: Optional[str] = Query(None, description="Language: ar|en"),
    x_lang: Optional[str] = Header(None, description="Language toggle: ar|en"),
    x_language: Optional[str] = Header(None, description="Language toggle: ar|en"),
):
    """
    Get basic case info with cached summary.
    """
    language = get_language(x_lang, x_language, lang)

    resolved_case_id = resolve_case_id(case_id)
    docs = get_case_documents(resolved_case_id)
    if not docs:
        raise HTTPException(
            status_code=404,
            detail={
                "error_ar": "القضية غير موجودة",
                "error_en": "Case not found" if language == "en" else "",
                "code": "CASE_NOT_FOUND",
            },
        )

    summary_data = get_or_create_summary(resolved_case_id, lang=language)
    summary_structured = summary_data.get("summary_structured_en") if language == "en" else summary_data.get("summary_structured_ar")

    return {
        "case_id": resolved_case_id,
        "case_number_ar": f"قضية رقم {_case_suffix(resolved_case_id)}",
        "case_number_en": f"Case No. {_case_suffix(resolved_case_id)}" if language == "en" else "",
        "document_count": len(docs),
        "summary_structured": summary_structured or {},
        "has_summary": bool(summary_structured),
        "language": language,
    }


@router.post("/cases/{case_id}/summary")
async def regenerate_case_summary(
    case_id: str,
    response: Response,
    lang: Optional[str] = Query(None, description="Language: ar|en"),
    refresh: bool = Query(False, description="Force refresh"),
    debug: bool = Query(False, description="Include debug info"),
    body: Optional[SummaryRequest] = None,
    x_lang: Optional[str] = Header(None, description="Language toggle: ar|en"),
    x_language: Optional[str] = Header(None, description="Language toggle: ar|en"),
):
    """
    Generate or return cached case summary.
    """
    body_lang = body.lang if body and body.lang else None
    body_refresh = body.refresh if body and body.refresh is not None else None
    language = get_language(x_lang, x_language, body_lang or lang)
    refresh_flag = body_refresh if body_refresh is not None else refresh

    resolved_case_id = resolve_case_id(case_id)
    docs = get_case_documents(resolved_case_id)
    if not docs:
        raise HTTPException(
            status_code=404,
            detail={
                "error_ar": "القضية غير موجودة",
                "error_en": "Case not found" if language == "en" else "",
                "code": "CASE_NOT_FOUND",
            },
        )

    req_id = uuid.uuid4().hex[:8]

    start_total = time.perf_counter()
    summary_structured = {}
    debug_info = None
    cached_flag = False

    try:
        if debug:
            summary_structured, debug_info = generate_case_summary(
                resolved_case_id,
                language,
                use_openai=False,
                return_debug=True,
            )
            if debug_info is not None:
                try:
                    collection = get_collection()
                    data = collection.get(where={"case_id": resolved_case_id})
                    debug_info["chunk_count"] = len(data.get("ids") or [])
                except Exception:
                    debug_info["chunk_count"] = 0
                sample_text = " ".join((c.get("text_preview", "") for c in debug_info.get("retrieved_chunks", [])[:3]))
                debug_info["doc_language"] = detect_language(sample_text)
                debug_info["query_language"] = language
            cached = load_case_summary(resolved_case_id)
            summary_ar = summary_structured if language == "ar" else None
            summary_en = summary_structured if language == "en" else None
            save_case_summary(resolved_case_id, summary_ar, summary_en, cached=cached)
        else:
            summary_data = get_or_create_summary(
                resolved_case_id,
                lang=language,
                force_refresh=refresh_flag,
                use_openai=False,
            )
            summary_structured = summary_data.get("summary_structured_en") if language == "en" else summary_data.get("summary_structured_ar")
            cached_flag = bool(summary_data.get("cached"))
    except Exception as exc:
        log_event("summary_error", {"request_id": req_id, "case_id": case_id, "lang": language, "error": str(exc)})
        raise HTTPException(
            status_code=502,
            detail={
                "error_ar": "تعذر توليد الملخص بسبب خطأ في خدمة الذكاء الاصطناعي",
                "error_en": "Failed to generate summary due to OpenAI error",
                "code": "OPENAI_ERROR",
            },
        )

    if response is not None:
        retrieval_ms = (debug_info or {}).get("retrieval_ms", 0.0)
        llm_ms = (debug_info or {}).get("llm_ms", 0.0)
        response.headers["x-parse-time"] = "0.0"
        response.headers["x-retrieval-time"] = f"{retrieval_ms:.1f}"
        response.headers["x-llm-time"] = f"{llm_ms:.1f}"
        response.headers["x-total-time"] = f"{(time.perf_counter() - start_total) * 1000:.1f}"

    log_event(
        "summary_request",
        {
            "request_id": req_id,
            "case_id": resolved_case_id,
            "lang": language,
            "cached": bool(cached_flag),
        },
    )

    payload = {
        **(summary_structured or {}),
        "case_id": resolved_case_id,
        "language": language,
        "cached": bool(cached_flag),
    }
    if debug and debug_info is not None:
        debug_info["timings_ms"] = {
            "parse": 0.0,
            "retrieval": (debug_info or {}).get("retrieval_ms", 0.0),
            "llm": (debug_info or {}).get("llm_ms", 0.0),
            "total": (time.perf_counter() - start_total) * 1000,
        }
        payload["debug"] = debug_info

    return payload


@router.get("/cases/{case_id}/summary")
async def get_case_summary(
    case_id: str,
    response: Response,
    lang: Optional[str] = Query(None, description="Language: ar|en"),
    refresh: bool = Query(False, description="Force refresh"),
    debug: bool = Query(False, description="Include debug info"),
    x_lang: Optional[str] = Header(None, description="Language toggle: ar|en"),
    x_language: Optional[str] = Header(None, description="Language toggle: ar|en"),
):
    return await regenerate_case_summary(
        case_id=case_id,
        lang=lang,
        refresh=refresh,
        debug=debug,
        response=response,
        body=None,
        x_lang=x_lang,
        x_language=x_language,
    )


@router.get("/cases/{case_id}/rag_debug")
async def rag_debug(
    case_id: str,
    top_k: int = Query(8, ge=1, le=20),
    k: Optional[int] = Query(None, description="Alias for top_k"),
    q: Optional[str] = Query(None, description="Query text"),
):
    resolved_case_id = resolve_case_id(case_id)
    docs = get_case_documents(resolved_case_id)
    if not docs:
        raise HTTPException(status_code=404, detail={"error": "case not found"})

    query = q or "وقائع القضية"
    effective_top_k = k if k is not None else top_k
    chunks = retrieve_chunks(query=query, case_id=resolved_case_id, top_k=effective_top_k)

    try:
        collection = get_collection()
        data = collection.get(where={"case_id": resolved_case_id})
        chunk_count = len(data.get("ids") or [])
    except Exception:
        chunk_count = 0

    return {
        "case_id": resolved_case_id,
        "doc_count": len(docs),
        "chunk_count": chunk_count,
        "query": query,
        "top_k": effective_top_k,
        "retrieved_chunks": [
            {
                "chunk_id": c.chunk_id,
                "doc_id": c.doc_id,
                "filename": c.metadata.get("filename", ""),
                "page_number": c.page_number,
                "score": c.score,
                "text": c.text_ar,
            }
            for c in chunks
        ],
    }
