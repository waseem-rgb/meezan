"""
Rebuild RAG index from scratch.

Usage:
  python -m app.rag.rebuild --all
  python -m app.rag.rebuild --case 0002
"""

import argparse
import os
import shutil
from typing import Optional

from app.rag.ingest import ingest_case_folder, reindex_all_cases, get_all_case_ids, ingest_pdf
from app.config import get_settings

settings = get_settings()

SAMPLE_FILES = {
    "UAE-CASE-0002": "/mnt/data/case_02_مطالبة_مالية.pdf",
    "UAE-CASE-0003": "/mnt/data/case_03_تعويض_حادث.pdf",
}


def _ensure_sample_files():
    for case_id, src in SAMPLE_FILES.items():
        if not os.path.exists(src):
            continue
        case_dir = os.path.join(settings.cases_storage_dir, case_id)
        os.makedirs(case_dir, exist_ok=True)
        dst = os.path.join(case_dir, os.path.basename(src))
        if not os.path.exists(dst):
            shutil.copy2(src, dst)


def _resolve_case_id(case_input: str) -> str:
    case_input = case_input.strip()
    if not case_input:
        return case_input

    if case_input.upper().startswith("UAE-CASE-"):
        return case_input

    if case_input.isdigit():
        padded = case_input.zfill(4)
        candidate = f"UAE-CASE-{padded}"
        existing = [cid for cid in get_all_case_ids() if cid.endswith(padded)]
        return existing[0] if existing else candidate

    return case_input


def rebuild_all():
    _ensure_sample_files()
    result = reindex_all_cases()
    return result


def rebuild_case(case_input: str):
    _ensure_sample_files()
    case_id = _resolve_case_id(case_input)
    result = ingest_case_folder(case_id)
    result["resolved_case_id"] = case_id
    return result


def rebuild_case_pdf(case_input: str, pdf_path: str):
    case_id = _resolve_case_id(case_input)
    result = ingest_pdf(pdf_path, case_id)
    result["resolved_case_id"] = case_id
    return result


def main():
    parser = argparse.ArgumentParser(description="Rebuild RAG index")
    parser.add_argument("--all", action="store_true", help="Rebuild all cases")
    parser.add_argument("--case", type=str, help="Rebuild a single case")
    parser.add_argument("--pdf", type=str, help="PDF path for one-off ingest (requires --case)")
    args = parser.parse_args()

    if args.all:
        result = rebuild_all()
    elif args.case and args.pdf:
        result = rebuild_case_pdf(args.case, args.pdf)
    elif args.case:
        result = rebuild_case(args.case)
    else:
        parser.error("Provide --all or --case")
        return

    print(result)


if __name__ == "__main__":
    main()
