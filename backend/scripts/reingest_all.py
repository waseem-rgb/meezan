#!/usr/bin/env python3
"""
Meezan RAG Reingestion Script
Reliably rebuilds the vector index from case PDFs with detailed stats.

Usage:
    python -m scripts.reingest_all --reset_index
    python -m scripts.reingest_all --case_id UAE-CASE-0005
    python -m scripts.reingest_all --verbose
    python -m scripts.reingest_all --verify
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config import get_settings
from app.rag.ingest import (
    get_chroma_client,
    get_collection,
    ingest_case_folder,
    compute_doc_id,
    get_all_case_ids,
    get_case_documents,
    split_paragraphs,
    dedupe_paragraphs,
)
from app.utils.pdf_extract import extract_pdf_text
from app.utils.text_cleaner import clean_arabic, detect_reversed_arabic, get_arabic_ratio
from app.utils.section_extractor import extract_sections_from_pages, section_to_dict

settings = get_settings()


def print_header(msg: str):
    """Print formatted header."""
    print(f"\n{'='*60}")
    print(f"  {msg}")
    print(f"{'='*60}\n")


def print_stats(stats: Dict[str, Any]):
    """Print statistics in formatted way."""
    for key, value in stats.items():
        print(f"  {key}: {value}")


def analyze_pdf_quality(file_path: str, verbose: bool = False) -> Dict[str, Any]:
    """
    Analyze PDF text extraction quality with detailed stats.
    """
    start_time = time.time()
    
    try:
        pages = extract_pdf_text(file_path)
        parse_ms = int((time.time() - start_time) * 1000)
        
        # Combine all text
        all_text = "\n".join(p or "" for p in pages)
        total_chars = len(all_text)
        
        # Arabic ratio
        arabic_ratio = get_arabic_ratio(all_text)
        
        # Check for reversed text
        reversed_detected = detect_reversed_arabic(all_text)
        
        # Paragraph analysis
        raw_paragraphs = []
        for page in pages:
            cleaned = clean_arabic(page or "")
            raw_paragraphs.extend(split_paragraphs(cleaned))
        
        # Dedupe stats
        deduped = dedupe_paragraphs(raw_paragraphs)
        
        # Section extraction
        sections = extract_sections_from_pages(pages)
        
        return {
            "page_count": len(pages),
            "total_chars": total_chars,
            "arabic_ratio": round(arabic_ratio, 2),
            "reversed_detected": reversed_detected,
            "raw_paragraphs": len(raw_paragraphs),
            "unique_paragraphs": len(deduped),
            "boilerplate_removed": len(raw_paragraphs) - len(deduped),
            "sections_found": list(sections.keys()),
            "time_parse_ms": parse_ms,
            "quality": (
                "good" if not reversed_detected and arabic_ratio > 0.5
                else "needs_fix" if reversed_detected
                else "low_arabic" if arabic_ratio < 0.3
                else "acceptable"
            )
        }
    except Exception as e:
        return {
            "error": str(e),
            "quality": "failed"
        }


def reingest_single_case(case_id: str, verbose: bool = False) -> Dict[str, Any]:
    """
    Reingest a single case with detailed stats.
    """
    start_time = time.time()
    
    case_dir = os.path.join(settings.cases_storage_dir, case_id)
    if not os.path.exists(case_dir):
        return {
            "success": False,
            "case_id": case_id,
            "error": f"Case directory not found: {case_dir}"
        }
    
    # Find PDFs
    pdf_files = [f for f in os.listdir(case_dir) if f.lower().endswith('.pdf')]
    if not pdf_files:
        return {
            "success": False,
            "case_id": case_id,
            "error": "No PDF files found"
        }
    
    # Analyze each PDF
    pdf_stats = []
    total_raw_paragraphs = 0
    total_unique_paragraphs = 0
    total_boilerplate = 0
    
    for pdf_file in pdf_files:
        pdf_path = os.path.join(case_dir, pdf_file)
        
        if verbose:
            print(f"    Analyzing: {pdf_file}")
        
        stats = analyze_pdf_quality(pdf_path, verbose)
        stats["filename"] = pdf_file
        pdf_stats.append(stats)
        
        if "raw_paragraphs" in stats:
            total_raw_paragraphs += stats["raw_paragraphs"]
            total_unique_paragraphs += stats["unique_paragraphs"]
            total_boilerplate += stats["boilerplate_removed"]
        
        if verbose:
            print(f"      Quality: {stats.get('quality', 'unknown')}")
            if stats.get('reversed_detected'):
                print(f"      ⚠ Reversed Arabic detected!")
    
    # Clear cached pages to force re-extraction with fixes
    for pdf_file in pdf_files:
        doc_id = compute_doc_id(case_id, pdf_file)
        cache_path = os.path.join(case_dir, f"{doc_id}_pages.json")
        if os.path.exists(cache_path):
            os.remove(cache_path)
            if verbose:
                print(f"    Cleared cache: {doc_id}_pages.json")
    
    # Reingest
    embed_start = time.time()
    result = ingest_case_folder(case_id)
    embed_ms = int((time.time() - embed_start) * 1000)
    
    elapsed = time.time() - start_time
    
    # Determine embedding model
    if settings.use_openai and settings.use_openai_embeddings:
        embedding_model = f"OpenAI: {settings.openai_embedding_model}"
    else:
        embedding_model = "SentenceTransformers: paraphrase-multilingual-MiniLM-L12-v2"
    
    # Build detailed stats
    ingest_stats = {
        "case_id": case_id,
        "success": result.get("success", False),
        "raw_paragraphs_count": total_raw_paragraphs,
        "unique_paragraphs_count": total_unique_paragraphs,
        "boilerplate_removed_count": total_boilerplate,
        "chunks_created": result.get("total_chunks", 0),
        "documents_processed": len(pdf_files),
        "embedding_model_used": embedding_model,
        "time_parse_ms": sum(s.get("time_parse_ms", 0) for s in pdf_stats),
        "time_embed_ms": embed_ms,
        "time_total_ms": int(elapsed * 1000),
        "pdf_analysis": pdf_stats,
    }
    
    # Save ingest report
    reports_dir = os.path.join(settings.cases_storage_dir, "..", "ingest_reports")
    os.makedirs(reports_dir, exist_ok=True)
    report_path = os.path.join(reports_dir, f"{case_id}.json")
    
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump({
            "timestamp": datetime.utcnow().isoformat(),
            **ingest_stats
        }, f, ensure_ascii=False, indent=2)
    
    return ingest_stats


def reingest_all(
    cases_dir: str,
    reset_index: bool = False,
    verbose: bool = False,
    case_filter: Optional[str] = None
) -> Dict[str, Any]:
    """
    Reingest all cases with detailed reporting.
    """
    start_time = time.time()
    
    print_header("Meezan RAG Reingestion")
    print(f"Cases directory: {cases_dir}")
    print(f"Reset index: {reset_index}")
    print(f"Verbose: {verbose}")
    print(f"DEMO_AR_ONLY: {settings.demo_ar_only}")
    if case_filter:
        print(f"Filter: {case_filter}")
    
    # Validate directory
    if not os.path.exists(cases_dir):
        return {"success": False, "error": f"Cases directory not found: {cases_dir}"}
    
    # Get case IDs
    case_ids = []
    for name in sorted(os.listdir(cases_dir)):
        case_path = os.path.join(cases_dir, name)
        if os.path.isdir(case_path) and not name.startswith('.') and not name.startswith('_'):
            if case_filter and not name.startswith(case_filter):
                continue
            case_ids.append(name)
    
    print(f"\nFound {len(case_ids)} cases to process")
    
    # Reset index if requested
    if reset_index:
        print("\n[Step 1] Resetting ChromaDB index...")
        try:
            client = get_chroma_client()
            try:
                client.delete_collection(settings.chroma_collection_name)
                print("  ✓ Deleted existing collection")
            except Exception:
                print("  ℹ No existing collection to delete")
            
            # Clear global collection reference
            import app.rag.ingest as ingest_module
            ingest_module._collection = None
            
            # Clear all cached summaries
            for cid in case_ids:
                summary_path = os.path.join(cases_dir, cid, "case_summary.json")
                if os.path.exists(summary_path):
                    os.remove(summary_path)
            print("  ✓ Cleared cached summaries")
            
        except Exception as e:
            print(f"  ⚠ Warning: Could not fully reset: {e}")
    
    # Process each case
    print(f"\n[Step 2] Processing {len(case_ids)} cases...")
    
    results = []
    total_chunks = 0
    total_raw = 0
    total_unique = 0
    total_boilerplate = 0
    successful = 0
    failed = 0
    
    for i, case_id in enumerate(case_ids, 1):
        print(f"\n[{i}/{len(case_ids)}] {case_id}")
        
        result = reingest_single_case(case_id, verbose=verbose)
        results.append(result)
        
        if result.get("success"):
            successful += 1
            chunks = result.get("chunks_created", 0)
            total_chunks += chunks
            total_raw += result.get("raw_paragraphs_count", 0)
            total_unique += result.get("unique_paragraphs_count", 0)
            total_boilerplate += result.get("boilerplate_removed_count", 0)
            print(f"  ✓ {chunks} chunks | {result.get('unique_paragraphs_count', 0)} unique paras")
        else:
            failed += 1
            print(f"  ✗ Failed: {result.get('error', 'Unknown')}")
    
    elapsed = time.time() - start_time
    
    # Summary
    print_header("Reingestion Complete")
    summary = {
        "success": failed == 0,
        "total_cases": len(case_ids),
        "successful": successful,
        "failed": failed,
        "total_chunks": total_chunks,
        "total_raw_paragraphs": total_raw,
        "total_unique_paragraphs": total_unique,
        "total_boilerplate_removed": total_boilerplate,
        "dedup_ratio": round((total_raw - total_unique) / max(1, total_raw) * 100, 1),
        "elapsed_seconds": round(elapsed, 2),
        "cases_per_second": round(len(case_ids) / max(1, elapsed), 2),
    }
    print_stats(summary)
    
    # Save manifest
    manifest_path = os.path.join(cases_dir, "_reingestion_manifest.json")
    manifest = {
        "timestamp": datetime.utcnow().isoformat(),
        "config": {
            "demo_ar_only": settings.demo_ar_only,
            "chunk_size": settings.chunk_size,
            "chunk_overlap": settings.chunk_overlap,
            "embedding_model": "OpenAI" if settings.use_openai_embeddings else "SentenceTransformers",
        },
        "summary": summary,
        "results": results,
    }
    with open(manifest_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    print(f"\n✓ Manifest saved: {manifest_path}")
    
    return summary


def verify_index() -> Dict[str, Any]:
    """
    Verify the current index state.
    """
    print_header("Index Verification")
    
    try:
        collection = get_collection()
        chunk_count = collection.count()
        
        # Get unique case IDs in index
        all_data = collection.get(include=["metadatas"])
        case_ids_in_index = set()
        section_counts = {}
        
        for meta in (all_data.get("metadatas") or []):
            if meta:
                if "case_id" in meta:
                    case_ids_in_index.add(meta["case_id"])
                section = meta.get("section_name", "unknown")
                section_counts[section] = section_counts.get(section, 0) + 1
        
        result = {
            "index_path": settings.chroma_persist_dir,
            "collection_name": settings.chroma_collection_name,
            "total_chunks": chunk_count,
            "unique_cases": len(case_ids_in_index),
            "case_ids": sorted(case_ids_in_index),
            "section_distribution": section_counts,
        }
        
        print_stats({
            "Total chunks": chunk_count,
            "Unique cases": len(case_ids_in_index),
            "Index path": settings.chroma_persist_dir,
        })
        
        print("\nSection distribution:")
        for section, count in sorted(section_counts.items(), key=lambda x: -x[1]):
            print(f"  {section}: {count}")
        
        return result
        
    except Exception as e:
        print(f"Error verifying index: {e}")
        return {"error": str(e)}


def main():
    parser = argparse.ArgumentParser(
        description="Meezan RAG Reingestion Script",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Full reindex with reset
  python -m scripts.reingest_all --reset_index

  # Verbose output with stats
  python -m scripts.reingest_all --reset_index --verbose

  # Single case
  python -m scripts.reingest_all --case_id UAE-CASE-0005

  # Verify current index
  python -m scripts.reingest_all --verify
        """
    )
    
    parser.add_argument(
        "--cases_dir",
        type=str,
        default=settings.cases_storage_dir,
        help="Path to cases storage directory"
    )
    parser.add_argument(
        "--reset_index",
        action="store_true",
        help="Delete and recreate the entire index + clear cached summaries"
    )
    parser.add_argument(
        "--case_id",
        type=str,
        help="Process only this specific case ID"
    )
    parser.add_argument(
        "--filter",
        type=str,
        dest="case_filter",
        help="Process only cases starting with this prefix"
    )
    parser.add_argument(
        "--verbose", "-v",
        action="store_true",
        help="Print detailed progress and analysis"
    )
    parser.add_argument(
        "--verify",
        action="store_true",
        help="Verify current index state without reingesting"
    )
    
    args = parser.parse_args()
    
    # Verify only
    if args.verify:
        verify_index()
        return
    
    # Single case
    if args.case_id:
        print_header(f"Reingesting {args.case_id}")
        result = reingest_single_case(args.case_id, verbose=args.verbose)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if not result.get("success"):
            sys.exit(1)
        return
    
    # Full reingestion
    result = reingest_all(
        cases_dir=args.cases_dir,
        reset_index=args.reset_index,
        verbose=args.verbose,
        case_filter=args.case_filter
    )
    
    if not result.get("success"):
        sys.exit(1)


if __name__ == "__main__":
    main()
