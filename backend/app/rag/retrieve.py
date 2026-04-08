"""
Meezan RAG Retrieval Module
Vector search and result processing
"""

import json
from typing import List, Optional, Dict
from openai import OpenAI
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError

from app.config import get_settings
from app.rag.schema import RetrievedChunk, Citation
from app.rag.ingest import get_collection
from app.rag.prompts import QUERY_REWRITE_PROMPT
from app.utils.lang import normalize_arabic

HEADING_HINTS = [
    "الوقائع",
    "طلبات",
    "الدفوع",
    "الحكم",
    "المنطوق",
    "الأسباب",
    "Facts",
    "Requests",
    "Defenses",
    "Judgment",
    "Decision",
]


def _heading_boost(text: str) -> float:
    if not text:
        return 0.0
    for hint in HEADING_HINTS:
        if hint in text:
            return 0.2
    return 0.0

settings = get_settings()

def _lexical_score(query: str, text: str) -> float:
    if not query or not text:
        return 0.0
    q = normalize_arabic(query)
    t = normalize_arabic(text)
    if not q or not t:
        return 0.0
    if q in t:
        return 1.0
    q_tokens = set(q.split())
    t_tokens = set(t.split())
    if not q_tokens or not t_tokens:
        return 0.0
    overlap = q_tokens.intersection(t_tokens)
    return len(overlap) / max(1, len(q_tokens))

def rewrite_query(query: str) -> str:
    """
    Rewrite query for better retrieval while preserving meaning.
    Only if OpenAI is available.
    """
    if not settings.use_openai:
        return query
    
    try:
        client = OpenAI(api_key=settings.openai_api_key)

        def _call_openai():
            return client.chat.completions.create(
                model=settings.openai_chat_model,
                messages=[
                    {"role": "system", "content": "أعد صياغة الاستعلام لتحسين البحث مع الحفاظ على المعنى."},
                    {"role": "user", "content": QUERY_REWRITE_PROMPT.format(original_query=query)}
                ],
                temperature=0.3,
                max_tokens=200,
                timeout=5,
            )

        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(_call_openai)
            response = future.result(timeout=6)

        rewritten = response.choices[0].message.content.strip()
        return rewritten if rewritten else query
    except (FutureTimeoutError, Exception) as e:
        print(f"Query rewrite failed: {e}")
        return query


def retrieve_chunks(
    query: str,
    case_id: Optional[str] = None,
    top_k: int = None,
    include_similar_cases: bool = False
) -> List[RetrievedChunk]:
    """
    Retrieve relevant chunks from vector store.
    
    Args:
        query: Search query
        case_id: Optional case ID to filter by
        top_k: Number of results to return
        include_similar_cases: If True, also search across all cases after case_id results
    
    Returns:
        List of retrieved chunks with scores
    """
    top_k = top_k or settings.top_k_retrieval
    initial_k = max(top_k * 3, 20)
    collection = get_collection()
    
    # Normalize query for embedding
    normalized_query = normalize_arabic(query)
    
    # Keep query stable to avoid mismatched retrieval across languages
    rewritten_query = normalized_query
    
    results = []
    
    # First: retrieve from specific case
    if case_id:
        case_results = collection.query(
            query_texts=[rewritten_query],
            n_results=initial_k,
            where={"case_id": case_id}
        )

        if case_results and case_results['ids'] and case_results['ids'][0]:
            for i, chunk_id in enumerate(case_results['ids'][0]):
                metadata = case_results['metadatas'][0][i] if case_results['metadatas'] else {}
                distance = case_results['distances'][0][i] if case_results['distances'] else 0

                # Convert distance to similarity score (ChromaDB uses L2 distance)
                score = 1 / (1 + distance)

                results.append(RetrievedChunk(
                    chunk_id=chunk_id,
                    case_id=metadata.get('case_id', case_id),
                    doc_id=metadata.get('doc_id', ''),
                    page_number=metadata.get('page_number', 0),
                    text_ar=metadata.get('text_ar', ''),
                    text_norm=case_results['documents'][0][i] if case_results['documents'] else '',
                    score=score,
                    metadata=metadata
                ))
        else:
            # Fallback: query without filter and filter client-side
            fallback_results = collection.query(
                query_texts=[rewritten_query],
                n_results=max(initial_k * 2, top_k * 5),
            )
            if fallback_results and fallback_results['ids'] and fallback_results['ids'][0]:
                for i, chunk_id in enumerate(fallback_results['ids'][0]):
                    metadata = fallback_results['metadatas'][0][i] if fallback_results['metadatas'] else {}
                    if metadata.get('case_id') != case_id:
                        continue
                    distance = fallback_results['distances'][0][i] if fallback_results['distances'] else 0
                    score = 1 / (1 + distance)
                    results.append(RetrievedChunk(
                        chunk_id=chunk_id,
                        case_id=metadata.get('case_id', case_id),
                        doc_id=metadata.get('doc_id', ''),
                        page_number=metadata.get('page_number', 0),
                        text_ar=metadata.get('text_ar', ''),
                        text_norm=fallback_results['documents'][0][i] if fallback_results['documents'] else '',
                        score=score,
                        metadata=metadata
                    ))
                    if len(results) >= top_k:
                        break

            # Secondary fallback: lexical search within case documents
            if not results:
                case_data = collection.get(where={"case_id": case_id})
                ids = case_data.get("ids") or []
                metadatas = case_data.get("metadatas") or []
                documents = case_data.get("documents") or []
                scored = []
                for i, chunk_id in enumerate(ids):
                    metadata = metadatas[i] if i < len(metadatas) else {}
                    text = metadata.get("text_ar") or (documents[i] if i < len(documents) else "")
                    score = _lexical_score(rewritten_query, text)
                    if score <= 0:
                        continue
                    scored.append((score, chunk_id, metadata, text))
                scored.sort(key=lambda x: x[0], reverse=True)
                for score, chunk_id, metadata, text in scored[:top_k]:
                    results.append(RetrievedChunk(
                        chunk_id=chunk_id,
                        case_id=metadata.get('case_id', case_id),
                        doc_id=metadata.get('doc_id', ''),
                        page_number=metadata.get('page_number', 0),
                        text_ar=metadata.get('text_ar', ''),
                        text_norm=text,
                        score=score,
                        metadata=metadata
                    ))
    
    # Second: optionally include similar cases
    if include_similar_cases and len(results) < top_k:
        remaining = top_k - len(results)
        
        # Query without case filter
        similar_results = collection.query(
            query_texts=[rewritten_query],
            n_results=max(initial_k, remaining + len(results)),  # Get extra to filter
            where={"case_id": {"$ne": case_id}} if case_id else None
        )
        
        if similar_results and similar_results['ids'] and similar_results['ids'][0]:
            existing_ids = {r.chunk_id for r in results}
            
            for i, chunk_id in enumerate(similar_results['ids'][0]):
                if chunk_id in existing_ids:
                    continue
                if len(results) >= top_k:
                    break
                    
                metadata = similar_results['metadatas'][0][i] if similar_results['metadatas'] else {}
                distance = similar_results['distances'][0][i] if similar_results['distances'] else 0
                score = 1 / (1 + distance)
                
                results.append(RetrievedChunk(
                    chunk_id=chunk_id,
                    case_id=metadata.get('case_id', ''),
                    doc_id=metadata.get('doc_id', ''),
                    page_number=metadata.get('page_number', 0),
                    text_ar=metadata.get('text_ar', ''),
                    text_norm=similar_results['documents'][0][i] if similar_results['documents'] else '',
                    score=score,
                    metadata=metadata
                ))
    
    # If no case_id specified, do a general search
    if not case_id:
        general_results = collection.query(
            query_texts=[rewritten_query],
            n_results=initial_k
        )
        
        if general_results and general_results['ids'] and general_results['ids'][0]:
            for i, chunk_id in enumerate(general_results['ids'][0]):
                metadata = general_results['metadatas'][0][i] if general_results['metadatas'] else {}
                distance = general_results['distances'][0][i] if general_results['distances'] else 0
                score = 1 / (1 + distance)
                
                results.append(RetrievedChunk(
                    chunk_id=chunk_id,
                    case_id=metadata.get('case_id', ''),
                    doc_id=metadata.get('doc_id', ''),
                    page_number=metadata.get('page_number', 0),
                    text_ar=metadata.get('text_ar', ''),
                    text_norm=general_results['documents'][0][i] if general_results['documents'] else '',
                    score=score,
                    metadata=metadata
                ))
    
    # Rerank by lexical overlap + heading boost + frequency penalty
    for item in results:
        text = item.text_ar or ""
        base = item.score
        lexical = _lexical_score(rewritten_query, text)
        heading = _heading_boost(text)
        freq = item.metadata.get("frequency", 1) or 1
        freq_penalty = 0.05 * max(0, freq - 1)
        item.score = base + lexical + heading - freq_penalty

    results.sort(key=lambda x: x.score, reverse=True)

    return results[:top_k]


def chunks_to_citations(chunks: List[RetrievedChunk]) -> List[Citation]:
    """Convert retrieved chunks to citation format"""
    citations = []
    for chunk in chunks:
        citations.append(Citation(
            doc_id=chunk.doc_id,
            page=chunk.page_number,
            chunk_id=chunk.chunk_id,
            quote_ar=chunk.text_ar[:500] if chunk.text_ar else "",  # Limit quote length
            quote_en=""  # Will be filled by LLM translation
        ))
    return citations


def format_chunks_for_prompt(chunks: List[RetrievedChunk]) -> str:
    """Format retrieved chunks for inclusion in LLM prompt"""
    formatted = []
    for i, chunk in enumerate(chunks, 1):
        formatted.append(f"""[مقطع {i}]
معرف المستند: {chunk.doc_id}
الصفحة: {chunk.page_number}
معرف المقطع: {chunk.chunk_id}
النص:
{chunk.text_ar}
---""")
    return "\n\n".join(formatted)


def search_cases(query: str, limit: int = 20) -> List[Dict]:
    """
    Search for cases matching a query.
    Returns case IDs and match scores.
    """
    collection = get_collection()
    normalized_query = normalize_arabic(query)
    
    results = collection.query(
        query_texts=[normalized_query],
        n_results=limit
    )
    
    # Group by case_id and find best score per case
    case_scores = {}
    
    if results and results['ids'] and results['ids'][0]:
        for i, chunk_id in enumerate(results['ids'][0]):
            metadata = results['metadatas'][0][i] if results['metadatas'] else {}
            case_id = metadata.get('case_id', '')
            distance = results['distances'][0][i] if results['distances'] else 0
            score = 1 / (1 + distance)
            
            if case_id not in case_scores or score > case_scores[case_id]['score']:
                case_scores[case_id] = {
                    'case_id': case_id,
                    'score': score,
                    'best_match': metadata.get('text_ar', '')[:200]
                }
    
    return sorted(case_scores.values(), key=lambda x: x['score'], reverse=True)
