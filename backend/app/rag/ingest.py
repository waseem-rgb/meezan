"""
Meezan RAG Ingestion Pipeline
PDF extraction, chunking, and embedding storage
Arabic-First Text Processing
"""

import os
import re
import json
import hashlib
from collections import Counter
from datetime import datetime
from typing import List, Dict, Optional, Tuple

import chromadb
from chromadb.config import Settings as ChromaSettings

from app.config import get_settings
from app.rag.schema import CaseDocument, CaseChunk
from app.utils.pdf_extract import extract_pdf_text
from app.utils.lang import normalize_arabic
from app.utils.text_cleaner import clean_arabic

settings = get_settings()

_chroma_client = None
_collection = None


def get_chroma_client():
    """Get or create ChromaDB client"""
    global _chroma_client
    if _chroma_client is None:
        os.makedirs(settings.chroma_persist_dir, exist_ok=True)
        _chroma_client = chromadb.PersistentClient(
            path=settings.chroma_persist_dir,
            settings=ChromaSettings(anonymized_telemetry=False)
        )
    return _chroma_client


def get_collection():
    """Get or create the cases collection"""
    global _collection
    if _collection is None:
        client = get_chroma_client()

        if settings.use_openai and settings.use_openai_embeddings:
            from chromadb.utils.embedding_functions import OpenAIEmbeddingFunction
            embedding_fn = OpenAIEmbeddingFunction(
                api_key=settings.openai_api_key,
                model_name=settings.openai_embedding_model
            )
        else:
            from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction
            embedding_fn = SentenceTransformerEmbeddingFunction(
                model_name="paraphrase-multilingual-MiniLM-L12-v2"
            )

        _collection = client.get_or_create_collection(
            name=settings.chroma_collection_name,
            embedding_function=embedding_fn,
            metadata={"description": "Meezan judicial case documents"}
        )
    return _collection


def compute_doc_id(case_id: str, filename: str) -> str:
    base = f"{case_id}|{filename}".encode("utf-8")
    digest = hashlib.sha1(base).hexdigest()[:12]
    return f"doc-{digest}"


def compute_chunk_id(case_id: str, doc_id: str, page_num: int, chunk_idx: int) -> str:
    base = f"{case_id}|{doc_id}|{page_num}|{chunk_idx}".encode("utf-8")
    digest = hashlib.sha1(base).hexdigest()[:16]
    return f"chunk-{digest}"


BOILERPLATE_PATTERNS = [
    re.compile(r"^وحيث\\s"),
    re.compile(r"^ولما\\s"),
    re.compile(r"^بعد\\sالاطلاع"),
    re.compile(r"^المحكمة\\s"),
]

BOILERPLATE_MIN_REPEAT = 3


def _pages_cache_path(case_id: str, doc_id: str) -> str:
    return os.path.join(settings.cases_storage_dir, case_id, f"{doc_id}_pages.json")


def _load_cached_pages(case_id: str, doc_id: str) -> Optional[List[str]]:
    path = _pages_cache_path(case_id, doc_id)
    if not os.path.exists(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        pages = data.get("pages")
        return pages if isinstance(pages, list) else None
    except Exception:
        return None


def _save_cached_pages(case_id: str, doc_id: str, filename: str, pages: List[str]) -> None:
    path = _pages_cache_path(case_id, doc_id)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    payload = {
        "case_id": case_id,
        "doc_id": doc_id,
        "filename": filename,
        "pages": pages,
        "updated_at": datetime.utcnow().isoformat(),
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def split_paragraphs(text: str) -> List[str]:
    cleaned = text.replace("\r\n", "\n")
    paragraphs = [p.strip() for p in re.split(r"\n\\s*\n+", cleaned) if p.strip()]
    normalized = []
    for para in paragraphs:
        para = re.sub(r"\s*\n\s*", " ", para).strip()
        if para:
            normalized.append(para)
    return normalized


def _normalize_for_hash(text: str) -> str:
    return normalize_arabic(clean_arabic(text))


def dedupe_paragraphs(paragraphs: List[str]) -> List[Dict[str, object]]:
    normalized = [_normalize_for_hash(p) for p in paragraphs]
    counts = Counter(normalized)
    seen = set()
    filtered = []
    for para, norm in zip(paragraphs, normalized):
        if not norm:
            continue
        if any(pattern.match(para) for pattern in BOILERPLATE_PATTERNS) and counts[norm] >= BOILERPLATE_MIN_REPEAT:
            continue
        if norm in seen:
            continue
        seen.add(norm)
        filtered.append({
            "text": para,
            "norm": norm,
            "freq": counts[norm],
        })
    return filtered


def chunk_paragraphs(paragraphs: List[Dict[str, object]], chunk_size: int, overlap: int) -> List[Tuple[str, int, int, int]]:
    if not paragraphs:
        return []

    spans = []
    cursor = 0
    for item in paragraphs:
        text = item["text"]
        start = cursor
        end = start + len(text)
        spans.append((start, end))
        cursor = end + 2

    chunks = []
    i = 0
    while i < len(paragraphs):
        j = i
        length = 0
        while j < len(paragraphs):
            para_len = len(paragraphs[j]["text"]) + 2
            if length + para_len > chunk_size and j > i:
                break
            length += para_len
            j += 1

        chunk_text = "\n\n".join(paragraphs[k]["text"] for k in range(i, j))
        char_start = spans[i][0]
        char_end = spans[j - 1][1]
        max_freq = max(int(paragraphs[k]["freq"]) for k in range(i, j))
        chunks.append((chunk_text, char_start, char_end, max_freq))

        if j >= len(paragraphs):
            break

        overlap_chars = 0
        k = j - 1
        while k > i and overlap_chars < overlap:
            overlap_chars += len(paragraphs[k]["text"]) + 2
            k -= 1
        overlap_paras = j - 1 - k
        i = max(j - overlap_paras, i + 1)

    return chunks


def ingest_pdf(
    file_path: str,
    case_id: str,
    doc_id: Optional[str] = None
) -> Dict:
    """
    Ingest a PDF file into the vector store.
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"PDF file not found: {file_path}")

    filename = os.path.basename(file_path)
    doc_id = doc_id or compute_doc_id(case_id, filename)

    cached_pages = _load_cached_pages(case_id, doc_id)
    if cached_pages is None:
        pages_text = extract_pdf_text(file_path)
        _save_cached_pages(case_id, doc_id, filename, pages_text)
    else:
        pages_text = cached_pages

    if not pages_text:
        return {
            "success": False,
            "error": "No text extracted from PDF",
            "doc_id": doc_id,
            "case_id": case_id
        }

    collection = get_collection()

    chunk_ids = []
    chunk_texts = []
    chunk_metadatas = []

    for page_num, page_text in enumerate(pages_text, 1):
        if not (page_text or "").strip():
            continue

        cleaned_page_text = clean_arabic(page_text)
        if not cleaned_page_text:
            continue

        paragraphs = split_paragraphs(cleaned_page_text)
        deduped = dedupe_paragraphs(paragraphs)
        page_chunks = chunk_paragraphs(deduped, settings.chunk_size, settings.chunk_overlap)

        for chunk_idx, (chunk_content, char_start, char_end, freq) in enumerate(page_chunks):
            chunk_id = compute_chunk_id(case_id, doc_id, page_num, chunk_idx)

            cleaned_chunk = clean_arabic(chunk_content)
            normalized = normalize_arabic(cleaned_chunk)

            chunk = CaseChunk(
                chunk_id=chunk_id,
                case_id=case_id,
                doc_id=doc_id,
                page_number=page_num,
                text_ar=cleaned_chunk,
                text_norm=normalized,
                char_start=char_start,
                char_end=char_end
            )

            chunk_ids.append(chunk.chunk_id)
            chunk_texts.append(normalized)
            chunk_metadatas.append({
                "case_id": case_id,
                "doc_id": doc_id,
                "filename": filename,
                "page_number": page_num,
                "text_ar": cleaned_chunk,
                "language": "ar",
                "frequency": freq,
                "char_start": char_start,
                "char_end": char_end
            })

    if chunk_ids:
        collection.add(
            ids=chunk_ids,
            documents=chunk_texts,
            metadatas=chunk_metadatas
        )

    doc_metadata = CaseDocument(
        doc_id=doc_id,
        case_id=case_id,
        filename=filename,
        page_count=len(pages_text),
        uploaded_at=datetime.utcnow().isoformat(),
        file_path=file_path
    )

    metadata_dir = os.path.join(settings.cases_storage_dir, case_id)
    os.makedirs(metadata_dir, exist_ok=True)
    metadata_path = os.path.join(metadata_dir, f"{doc_id}_metadata.json")

    with open(metadata_path, 'w', encoding='utf-8') as f:
        json.dump(doc_metadata.model_dump(), f, ensure_ascii=False, indent=2)

    return {
        "success": True,
        "doc_id": doc_id,
        "case_id": case_id,
        "chunks_created": len(chunk_ids),
        "pages_processed": len(pages_text),
        "filename": filename
    }


def ingest_case_folder(case_id: str) -> Dict:
    """
    Ingest all PDFs from a case folder.
    """
    case_dir = os.path.join(settings.cases_storage_dir, case_id)

    if not os.path.exists(case_dir):
        return {
            "success": False,
            "error": f"Case directory not found: {case_dir}",
            "case_id": case_id
        }

    global _collection
    if not settings.use_openai_embeddings:
        _collection = None
    collection = get_collection()
    try:
        collection.delete(where={"case_id": case_id})
    except Exception:
        pass

    results = []
    total_chunks = 0

    for filename in os.listdir(case_dir):
        if filename.lower().endswith('.pdf'):
            file_path = os.path.join(case_dir, filename)
            doc_id = compute_doc_id(case_id, filename)
            result = ingest_pdf(file_path, case_id, doc_id=doc_id)
            results.append(result)
            if result.get("success"):
                total_chunks += result.get("chunks_created", 0)

    return {
        "success": True,
        "case_id": case_id,
        "documents_processed": len(results),
        "total_chunks": total_chunks,
        "details": results
    }


def reindex_all_cases() -> Dict:
    """
    Reindex all cases in the storage directory.
    Clears existing collection and re-ingests all PDFs.
    """
    global _collection

    client = get_chroma_client()
    try:
        client.delete_collection(settings.chroma_collection_name)
    except Exception:
        pass
    _collection = None

    results = []
    total_chunks = 0

    if os.path.exists(settings.cases_storage_dir):
        for case_id in os.listdir(settings.cases_storage_dir):
            case_dir = os.path.join(settings.cases_storage_dir, case_id)
            if os.path.isdir(case_dir):
                result = ingest_case_folder(case_id)
                results.append(result)
                if result.get("success"):
                    total_chunks += result.get("total_chunks", 0)

    return {
        "success": True,
        "cases_processed": len(results),
        "total_chunks": total_chunks,
        "details": results
    }


def get_case_documents(case_id: str) -> List[CaseDocument]:
    """Get all documents for a case (deduplicated)"""
    case_dir = os.path.join(settings.cases_storage_dir, case_id)
    documents = []
    seen = set()

    if os.path.exists(case_dir):
        for filename in os.listdir(case_dir):
            if filename.endswith('_metadata.json'):
                metadata_path = os.path.join(case_dir, filename)
                with open(metadata_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    key = data.get("file_path") or data.get("filename")
                    if key in seen:
                        continue
                    seen.add(key)
                    documents.append(CaseDocument(**data))

    return documents


def compute_dedup_stats(case_id: str) -> Dict[str, int]:
    """Compute raw vs unique paragraph counts using cached pages."""
    raw_count = 0
    unique_count = 0
    docs = get_case_documents(case_id)
    for doc in docs:
        pages = _load_cached_pages(case_id, doc.doc_id) or []
        for page in pages:
            cleaned_page = clean_arabic(page or "")
            paragraphs = split_paragraphs(cleaned_page)
            raw_count += len(paragraphs)
            deduped = dedupe_paragraphs(paragraphs)
            unique_count += len(deduped)
    return {"raw_paragraphs": raw_count, "unique_paragraphs": unique_count}


def get_all_case_ids() -> List[str]:
    """Get all case IDs in the system"""
    case_ids = []
    if os.path.exists(settings.cases_storage_dir):
        for name in os.listdir(settings.cases_storage_dir):
            case_dir = os.path.join(settings.cases_storage_dir, name)
            if os.path.isdir(case_dir):
                case_ids.append(name)
    return sorted(case_ids)
