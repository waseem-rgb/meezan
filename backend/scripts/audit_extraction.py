#!/usr/bin/env python3
"""
Audit script to investigate text extraction quality for specific cases.
"""

import sys
import os
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config import get_settings
from app.utils.pdf_extract import extract_pdf_text
from app.utils.text_cleaner import (
    clean_arabic, 
    detect_reversed_arabic, 
    get_arabic_ratio,
    fix_visual_order_arabic
)
from app.utils.section_extractor import extract_sections_from_pages
from app.rag.ingest import get_case_documents, get_collection

settings = get_settings()

# Keywords that MUST be preserved
CRITICAL_KEYWORDS = [
    "طلبات المدعي",
    "دفوع المدعى عليه",
    "الطلبات والدفوع",
    "الوقائع",
    "الأسباب",
    "المنطوق",
    "الحكم",
    "المحكمة",
    "المدعي",
    "المدعى عليه",
]


def audit_case(case_id: str):
    """Audit extraction for a specific case."""
    print(f"\n{'='*60}")
    print(f"  AUDITING: {case_id}")
    print(f"{'='*60}\n")
    
    # Get case documents
    docs = get_case_documents(case_id)
    if not docs:
        print(f"❌ No documents found for {case_id}")
        return
    
    for doc in docs:
        print(f"\n📄 Document: {doc.filename}")
        print(f"   Doc ID: {doc.doc_id}")
        print(f"   Pages: {doc.page_count}")
        
        # Find PDF path
        case_dir = os.path.join(settings.cases_storage_dir, case_id)
        pdf_path = os.path.join(case_dir, doc.filename)
        
        if not os.path.exists(pdf_path):
            print(f"   ❌ PDF not found: {pdf_path}")
            continue
        
        # Extract text
        try:
            pages = extract_pdf_text(pdf_path)
        except Exception as e:
            print(f"   ❌ Extraction failed: {e}")
            continue
        
        print(f"\n   📊 EXTRACTION ANALYSIS:")
        print(f"   Pages extracted: {len(pages)}")
        
        all_raw = "\n".join(p or "" for p in pages)
        all_cleaned = clean_arabic(all_raw)
        
        print(f"   Raw chars: {len(all_raw)}")
        print(f"   Cleaned chars: {len(all_cleaned)}")
        print(f"   Arabic ratio (raw): {get_arabic_ratio(all_raw):.2%}")
        print(f"   Arabic ratio (cleaned): {get_arabic_ratio(all_cleaned):.2%}")
        
        # Check reversal detection
        reversed_raw = detect_reversed_arabic(all_raw)
        reversed_cleaned = detect_reversed_arabic(all_cleaned)
        
        print(f"\n   🔄 REVERSAL DETECTION:")
        print(f"   Detected reversed (raw): {reversed_raw}")
        print(f"   Detected reversed (cleaned): {reversed_cleaned}")
        
        # Check for critical keywords in raw text
        print(f"\n   🔑 CRITICAL KEYWORDS IN RAW TEXT:")
        for kw in CRITICAL_KEYWORDS:
            found = kw in all_raw
            status = "✓" if found else "✗"
            print(f"   {status} '{kw}': {found}")
        
        # Check for critical keywords in cleaned text
        print(f"\n   🔑 CRITICAL KEYWORDS IN CLEANED TEXT:")
        for kw in CRITICAL_KEYWORDS:
            found = kw in all_cleaned
            status = "✓" if found else "✗"
            print(f"   {status} '{kw}': {found}")
        
        # Extract sections
        print(f"\n   📑 SECTION EXTRACTION:")
        sections = extract_sections_from_pages(pages)
        if sections:
            for name, section in sections.items():
                print(f"   ✓ {section.name_ar} ({name}): {len(section.content)} chars, pages {section.start_page}-{section.end_page}")
        else:
            print(f"   ❌ No sections detected")
        
        # Sample text from first few pages
        print(f"\n   📝 RAW TEXT SAMPLES (first 500 chars per page):")
        for i, page in enumerate(pages[:3], 1):
            sample = (page or "")[:500].replace("\n", " ")
            print(f"\n   Page {i}:")
            print(f"   {sample}...")
        
        # Check chunks in index
        print(f"\n   🗃️ CHUNKS IN INDEX:")
        try:
            collection = get_collection()
            case_data = collection.get(
                where={"case_id": case_id},
                include=["metadatas", "documents"]
            )
            chunk_count = len(case_data.get("ids", []))
            print(f"   Total chunks: {chunk_count}")
            
            # Check if critical keywords are in any chunk
            print(f"\n   🔍 KEYWORDS IN INDEXED CHUNKS:")
            for kw in CRITICAL_KEYWORDS[:5]:  # Check first 5
                found_in_chunks = False
                for meta in (case_data.get("metadatas") or []):
                    if meta and kw in (meta.get("text_ar") or ""):
                        found_in_chunks = True
                        break
                status = "✓" if found_in_chunks else "✗"
                print(f"   {status} '{kw}' in chunks: {found_in_chunks}")
                
        except Exception as e:
            print(f"   ❌ Could not check index: {e}")


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Audit case extraction")
    parser.add_argument("--case_id", default="UAE-CASE-0005", help="Case ID to audit")
    parser.add_argument("--all", action="store_true", help="Audit all cases")
    args = parser.parse_args()
    
    if args.all:
        from app.rag.ingest import get_all_case_ids
        case_ids = get_all_case_ids()[:5]  # First 5
        for cid in case_ids:
            audit_case(cid)
    else:
        audit_case(args.case_id)


if __name__ == "__main__":
    main()
