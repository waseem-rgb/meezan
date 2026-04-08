"""
Prompt inspection endpoints (dev only).
Arabic-Only Mode.
"""

from fastapi import APIRouter, Query

from app.rag.prompts import get_summary_prompt, get_qa_prompt

router = APIRouter()

# Output schemas as per requirements
SUMMARY_OUTPUT_SCHEMA = {
    "case_title": "string | null",
    "verified_facts": [{"text": "string", "citations": [{"doc": "string", "page": "number", "chunk_id": "string"}]}],
    "plaintiff_requests": [{"text": "string", "citations": [{"doc": "string", "page": "number", "chunk_id": "string"}]}],
    "defendant_defenses": [{"text": "string", "citations": [{"doc": "string", "page": "number", "chunk_id": "string"}]}],
    "key_dates_procedures": [{"date": "string | null", "event": "string", "citations": [{"doc": "string", "page": "number", "chunk_id": "string"}]}],
    "outcome_status": [{"text": "string", "citations": [{"doc": "string", "page": "number", "chunk_id": "string"}]}],
    "missing_from_file": [{"text": "string"}]
}

QA_OUTPUT_SCHEMA = {
    "answer": "string",
    "citations": [{"doc": "string", "page": "number", "chunk_id": "string"}],
    "not_found": "boolean",
    "followups": ["string"]
}


@router.get("/api/prompts/summary")
async def get_summary_prompt_endpoint(lang: str = Query("ar", description="Language (Arabic only)")):
    """
    Get summary prompt - Arabic only.
    """
    return {
        "language": "ar",
        "prompt": get_summary_prompt("ar"),
        "output_schema": SUMMARY_OUTPUT_SCHEMA,
        "note": "Arabic only mode - all summaries are in Arabic"
    }


@router.get("/api/prompts/qa")
async def get_qa_prompt_endpoint(lang: str = Query("ar", description="Language (Arabic only)")):
    """
    Get QA prompt - Arabic only.
    """
    return {
        "language": "ar",
        "prompt": get_qa_prompt("ar"),
        "output_schema": QA_OUTPUT_SCHEMA,
        "note": "Arabic only mode - all answers are in Arabic"
    }


@router.get("/api/prompts/schemas")
async def get_output_schemas():
    """
    Get the required output JSON schemas for summary and QA.
    """
    return {
        "summary_schema": SUMMARY_OUTPUT_SCHEMA,
        "qa_schema": QA_OUTPUT_SCHEMA,
        "language": "ar",
        "note": "All outputs must conform to these schemas exactly"
    }
