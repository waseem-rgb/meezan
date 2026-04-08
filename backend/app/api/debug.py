"""
Debug endpoints for RAG inspection (dev only).
Provides comprehensive timing, retrieval diagnostics, and extraction quality analysis.
"""

import time
import os
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Query, HTTPException

from app.config import get_settings
from app.rag.retrieve import retrieve_chunks
from app.rag.ingest import get_case_documents, get_collection, get_chroma_client, get_all_case_ids
from app.utils.case_id import resolve_case_id
from app.utils.pdf_extract import extract_pdf_text
from app.utils.text_cleaner import clean_arabic, detect_reversed_arabic, get_arabic_ratio, fix_visual_order_arabic
from app.utils.section_extractor import extract_sections_from_pages, section_to_dict, get_section_for_query

router = APIRouter()
settings = get_settings()


def _now_ms() -> float:
    return time.time() * 1000


def _arabic_ratio(text: str) -> float:
    """Calculate ratio of Arabic characters."""
    if not text:
        return 0.0
    import re
    arabic_count = len(re.findall(r'[\u0600-\u06FF]', text))
    total = len([c for c in text if c.isalpha()])
    return round(arabic_count / max(1, total), 2)


@router.get("/api/cases/{case_id}/extract_debug")
async def extract_debug(
    case_id: str,
    pages_to_sample: int = Query(3, ge=1, le=10, description="Number of pages to sample"),
):
    """
    Debug PDF extraction quality for a case.
    
    Returns:
    - doc_id, filename
    - page_count
    - For sampled pages: raw_text_sample, cleaned_text_sample, rtl_fixed_text_sample
    - Flags: detected_reversed_arabic
    """
    start_time = _now_ms()
    
    resolved_case_id = resolve_case_id(case_id)
    docs = get_case_documents(resolved_case_id)
    
    if not docs:
        raise HTTPException(
            status_code=404,
            detail={
                "error": "case_not_found",
                "message": f"القضية غير موجودة: {resolved_case_id}"
            }
        )
    
    results = []
    
    for doc in docs:
        doc_result = {
            "doc_id": doc.doc_id,
            "filename": doc.filename,
            "page_count": doc.page_count,
            "file_path": doc.file_path,
            "pages": []
        }
        
        # Extract pages
        try:
            if doc.file_path and os.path.exists(doc.file_path):
                pages = extract_pdf_text(doc.file_path)
            else:
                # Try to find file in case directory
                case_dir = os.path.join(settings.cases_storage_dir, resolved_case_id)
                pdf_path = os.path.join(case_dir, doc.filename)
                if os.path.exists(pdf_path):
                    pages = extract_pdf_text(pdf_path)
                else:
                    doc_result["error"] = f"PDF file not found: {pdf_path}"
                    results.append(doc_result)
                    continue
        except Exception as e:
            doc_result["error"] = f"Extraction failed: {str(e)}"
            results.append(doc_result)
            continue
        
        # Update page count
        doc_result["page_count"] = len(pages)
        
        # Sample pages
        sample_indices = list(range(min(pages_to_sample, len(pages))))
        
        for page_idx in sample_indices:
            page_num = page_idx + 1
            raw_text = pages[page_idx] if page_idx < len(pages) else ""
            
            # Clean text
            cleaned_text = clean_arabic(raw_text)
            
            # Check for reversed Arabic
            detected_reversed = detect_reversed_arabic(raw_text)
            
            # Apply RTL fix only if needed
            if detected_reversed:
                rtl_fixed = fix_visual_order_arabic(raw_text)
            else:
                rtl_fixed = raw_text
            
            # Sample first 800 chars
            page_data = {
                "page_number": page_num,
                "raw_text_sample": raw_text[:800] if raw_text else "",
                "cleaned_text_sample": cleaned_text[:800] if cleaned_text else "",
                "rtl_fixed_text_sample": rtl_fixed[:800] if rtl_fixed else "",
                "flags": {
                    "detected_reversed_arabic": detected_reversed,
                    "arabic_ratio_raw": _arabic_ratio(raw_text),
                    "arabic_ratio_cleaned": _arabic_ratio(cleaned_text),
                    "raw_length": len(raw_text) if raw_text else 0,
                    "cleaned_length": len(cleaned_text) if cleaned_text else 0,
                }
            }
            
            doc_result["pages"].append(page_data)
        
        # Extract sections
        try:
            sections = extract_sections_from_pages(pages)
            doc_result["sections"] = {
                name: section_to_dict(section)
                for name, section in sections.items()
            }
        except Exception as e:
            doc_result["sections_error"] = str(e)
        
        results.append(doc_result)
    
    total_ms = _now_ms() - start_time
    
    return {
        "case_id": resolved_case_id,
        "documents": results,
        "timings": {
            "total_ms": round(total_ms, 2)
        },
        "note": "Use this endpoint to verify text extraction quality before reingestion"
    }


@router.get("/debug/rag/case/{case_id}")
async def debug_rag_case(
    case_id: str,
    q: Optional[str] = Query(None, description="Query text"),
    top_k: int = Query(8, ge=1, le=20),
):
    """
    Debug RAG retrieval for a specific case.
    Returns retrieved chunks with timing information.
    """
    start_time = _now_ms()
    
    resolved_case_id = resolve_case_id(case_id)
    docs = get_case_documents(resolved_case_id)
    if not docs:
        raise HTTPException(status_code=404, detail={"error": "case not found"})

    query = q or "وقائع القضية"
    
    # Determine target section for query
    target_section = get_section_for_query(query)
    
    retrieval_start = _now_ms()
    chunks = retrieve_chunks(query=query, case_id=resolved_case_id, top_k=top_k)
    retrieval_ms = _now_ms() - retrieval_start
    
    doc_map = {doc.doc_id: doc.filename for doc in docs}
    total_ms = _now_ms() - start_time
    
    return {
        "case_id": resolved_case_id,
        "query": query,
        "top_k": top_k,
        "target_section": target_section,
        "retrieved_chunks": [
            {
                "chunk_id": c.chunk_id,
                "doc_id": c.doc_id,
                "filename": doc_map.get(c.doc_id, ""),
                "page_number": c.page_number,
                "score": round(c.score, 4),
                "section_name": c.metadata.get("section_name") if c.metadata else None,
                "text_preview": (c.text_ar or "")[:220] + "..." if len(c.text_ar or "") > 220 else (c.text_ar or ""),
            }
            for c in chunks
        ],
        "timings": {
            "retrieval_ms": round(retrieval_ms, 2),
            "total_ms": round(total_ms, 2),
        },
        "counts": {
            "docs_in_case": len(docs),
            "chunks_retrieved": len(chunks),
        }
    }


@router.get("/api/rag/debug")
async def rag_debug_global():
    """
    Global RAG system health and configuration.
    """
    start_time = _now_ms()
    
    try:
        client = get_chroma_client()
        collection = get_collection()
        chunk_count = collection.count()
        collection_name = settings.chroma_collection_name
        index_exists = True
    except Exception as e:
        chunk_count = 0
        collection_name = settings.chroma_collection_name
        index_exists = False
    
    case_ids = get_all_case_ids()
    
    # Get embedding model info
    if settings.use_openai and settings.use_openai_embeddings:
        embedding_model = f"OpenAI: {settings.openai_embedding_model}"
    else:
        embedding_model = "SentenceTransformers: paraphrase-multilingual-MiniLM-L12-v2"
    
    total_ms = _now_ms() - start_time
    
    return {
        "health": "ok" if index_exists and chunk_count > 0 else "degraded",
        "demo_ar_only": settings.demo_ar_only,
        "index_path": settings.chroma_persist_dir,
        "index_exists": index_exists,
        "collection_name": collection_name,
        "total_chunks": chunk_count,
        "total_cases": len(case_ids),
        "embedding_model": embedding_model,
        "openai_configured": settings.use_openai,
        "openai_chat_enabled": settings.use_openai_chat,
        "retrieval_settings": {
            "top_k_default": settings.top_k_retrieval,
            "chunk_size": settings.chunk_size,
            "chunk_overlap": settings.chunk_overlap,
        },
        "timeout_settings": {
            "pdf_parse_timeout_s": settings.pdf_parse_timeout_s,
            "retrieval_timeout_s": settings.retrieval_timeout_s,
            "llm_timeout_s": settings.llm_timeout_s,
            "total_request_timeout_s": settings.total_request_timeout_s,
        },
        "timings": {
            "query_ms": round(total_ms, 2),
        }
    }


@router.get("/api/cases/{case_id}/rag_debug")
async def case_rag_debug(
    case_id: str,
    q: Optional[str] = Query(None, description="Query text for retrieval test"),
    top_k: int = Query(8, ge=1, le=20),
):
    """
    Comprehensive RAG debug for a specific case.
    
    Returns:
    - case_id
    - doc_ids for that case
    - index_exists boolean
    - retrieval_top_k, rerank settings
    - retrieved_items[] with (doc_id, filename, score, text_preview, section_name)
    - timings (parse_ms, retrieval_ms, llm_ms, total_ms)
    - counts (pages, chunks, unique_chunks)
    """
    start_time = _now_ms()
    timings: Dict[str, float] = {}
    
    # Resolve case ID
    resolve_start = _now_ms()
    resolved_case_id = resolve_case_id(case_id)
    timings["resolve_ms"] = round(_now_ms() - resolve_start, 2)
    
    # Get case documents
    docs_start = _now_ms()
    docs = get_case_documents(resolved_case_id)
    timings["docs_lookup_ms"] = round(_now_ms() - docs_start, 2)
    
    if not docs:
        raise HTTPException(
            status_code=404, 
            detail={
                "error": "case_not_found",
                "case_id": resolved_case_id,
                "message": f"القضية غير موجودة: {resolved_case_id}"
            }
        )
    
    doc_ids = [doc.doc_id for doc in docs]
    doc_map = {doc.doc_id: doc.filename for doc in docs}
    
    # Check index
    index_start = _now_ms()
    try:
        collection = get_collection()
        index_exists = True
        
        # Get chunks count for this case
        case_data = collection.get(where={"case_id": resolved_case_id})
        case_chunk_count = len(case_data.get("ids", []))
    except Exception:
        index_exists = False
        case_chunk_count = 0
    timings["index_check_ms"] = round(_now_ms() - index_start, 2)
    
    # Retrieval test
    query = q or "وقائع القضية"
    target_section = get_section_for_query(query)
    
    retrieval_start = _now_ms()
    chunks = retrieve_chunks(query=query, case_id=resolved_case_id, top_k=top_k)
    timings["retrieval_ms"] = round(_now_ms() - retrieval_start, 2)
    
    # Calculate page count from docs
    total_pages = sum(doc.page_count for doc in docs)
    
    timings["total_ms"] = round(_now_ms() - start_time, 2)
    
    return {
        "case_id": resolved_case_id,
        "doc_ids": doc_ids,
        "index_exists": index_exists,
        "retrieval_top_k": top_k,
        "rerank_enabled": False,
        "query": query,
        "target_section": target_section,
        "retrieved_items": [
            {
                "chunk_id": c.chunk_id,
                "doc_id": c.doc_id,
                "filename": doc_map.get(c.doc_id, c.doc_id),
                "page": c.page_number,
                "score": round(c.score, 4),
                "section_name": c.metadata.get("section_name") if c.metadata else None,
                "text_preview": (c.text_ar or "")[:220] + "..." if len(c.text_ar or "") > 220 else (c.text_ar or ""),
            }
            for c in chunks
        ],
        "timings": timings,
        "counts": {
            "pages": total_pages,
            "docs": len(docs),
            "chunks_in_index": case_chunk_count,
            "chunks_retrieved": len(chunks),
        },
        "documents": [
            {
                "doc_id": doc.doc_id,
                "filename": doc.filename,
                "page_count": doc.page_count,
            }
            for doc in docs
        ]
    }


@router.get("/api/debug/timings")
async def debug_timings_test(
    case_id: str = Query(..., description="Case ID to test"),
    q: str = Query("ما هي وقائع القضية؟", description="Test query"),
):
    """
    Test endpoint to measure all RAG pipeline timings.
    """
    timings: Dict[str, float] = {}
    start_time = _now_ms()
    
    # 1. Case resolution
    t = _now_ms()
    resolved_case_id = resolve_case_id(case_id)
    timings["case_resolution_ms"] = round(_now_ms() - t, 2)
    
    # 2. Document lookup
    t = _now_ms()
    docs = get_case_documents(resolved_case_id)
    timings["doc_lookup_ms"] = round(_now_ms() - t, 2)
    
    if not docs:
        raise HTTPException(status_code=404, detail={"error": "case_not_found"})
    
    # 3. Collection access
    t = _now_ms()
    collection = get_collection()
    timings["collection_access_ms"] = round(_now_ms() - t, 2)
    
    # 4. Retrieval
    t = _now_ms()
    chunks = retrieve_chunks(query=q, case_id=resolved_case_id, top_k=8)
    timings["retrieval_ms"] = round(_now_ms() - t, 2)
    
    timings["total_ms"] = round(_now_ms() - start_time, 2)
    
    # Performance assessment
    if timings["total_ms"] < 2000:
        assessment = "ممتاز"
        assessment_detail = "الأداء ممتاز - أقل من 2 ثانية"
    elif timings["total_ms"] < 5000:
        assessment = "مقبول"
        assessment_detail = "الأداء مقبول - أقل من 5 ثواني"
    else:
        assessment = "بطيء"
        assessment_detail = "الأداء بطيء - يحتاج تحسين"
    
    return {
        "case_id": resolved_case_id,
        "query": q,
        "chunks_retrieved": len(chunks),
        "timings": timings,
        "performance_assessment": assessment,
        "performance_detail": assessment_detail,
        "timeout_config": {
            "retrieval_timeout_s": settings.retrieval_timeout_s,
            "total_timeout_s": settings.total_request_timeout_s,
        }
    }


@router.get("/api/debug/chunk_sample")
async def debug_chunk_sample(
    case_id: str = Query(..., description="Case ID"),
    limit: int = Query(5, ge=1, le=20, description="Number of chunks to sample"),
):
    """
    Get a sample of chunks from a case for quality inspection.
    """
    resolved_case_id = resolve_case_id(case_id)
    
    try:
        collection = get_collection()
        case_data = collection.get(
            where={"case_id": resolved_case_id},
            limit=limit,
            include=["documents", "metadatas"]
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail={"error": str(e)})
    
    samples = []
    ids = case_data.get("ids", [])
    docs = case_data.get("documents", [])
    metas = case_data.get("metadatas", [])
    
    for i, chunk_id in enumerate(ids):
        metadata = metas[i] if i < len(metas) else {}
        text = docs[i] if i < len(docs) else ""
        text_ar = metadata.get("text_ar", "")
        
        # Check for reversed text
        detected_reversed = detect_reversed_arabic(text_ar)
        
        samples.append({
            "chunk_id": chunk_id,
            "doc_id": metadata.get("doc_id", ""),
            "filename": metadata.get("filename", ""),
            "page": metadata.get("page_number", 0),
            "section_name": metadata.get("section_name"),
            "text_ar": text_ar,
            "text_normalized": text,
            "char_count": len(text),
            "arabic_ratio": _arabic_ratio(text),
            "detected_reversed": detected_reversed,
        })
    
    return {
        "case_id": resolved_case_id,
        "samples": samples,
        "total_chunks_sampled": len(samples),
    }
