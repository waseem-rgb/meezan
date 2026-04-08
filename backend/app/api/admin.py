"""
Meezan Admin API
PDF upload, reindexing, and system management
Demo mode: authorize via x-role header only
"""

import os
import shutil
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, HTTPException, Header, UploadFile, File, Form
from pydantic import BaseModel

from app.config import get_settings
from app.rag.ingest import ingest_pdf, ingest_case_folder, reindex_all_cases, get_all_case_ids, get_case_documents, compute_doc_id
from app.rag.summary import get_or_create_summary
from app.utils.pdf_extract import is_pdf_text_extractable
from app.utils.ocr import is_ocrmypdf_available, get_ocr_instructions

router = APIRouter()
settings = get_settings()


class ReindexRequest(BaseModel):
    case_id: Optional[str] = None


def require_admin(x_role: Optional[str]):
    if settings.demo_mode:
        return
    if x_role != "admin":
        raise HTTPException(
            status_code=401,
            detail={
                "error_ar": "هذه الخدمة تتطلب صلاحية المدير",
                "error_en": "Admin role required",
                "code": "ADMIN_REQUIRED",
            },
        )


@router.post("/upload")
async def upload_pdf(
    file: UploadFile = File(..., description="PDF file to upload"),
    case_id: str = Form(..., description="Case ID to associate with document"),
    x_role: Optional[str] = Header(None, description="User role: must be admin"),
):
    """
    Upload a PDF document and associate it with a case.
    Only accessible by admin role.
    """
    require_admin(x_role)

    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(
            status_code=400,
            detail={
                "error_ar": "يجب أن يكون الملف بصيغة PDF",
                "error_en": "File must be a PDF",
                "code": "INVALID_FILE_TYPE",
            },
        )

    case_dir = os.path.join(settings.cases_storage_dir, case_id)
    os.makedirs(case_dir, exist_ok=True)

    doc_id = compute_doc_id(case_id, file.filename.replace(' ', '_'))
    safe_filename = file.filename.replace(' ', '_')
    file_path = os.path.join(case_dir, safe_filename)

    try:
        with open(file_path, 'wb') as f:
            content = await file.read()
            f.write(content)
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={
                "error_ar": "فشل في حفظ الملف",
                "error_en": f"Failed to save file: {str(e)}",
                "code": "SAVE_FAILED",
            },
        )

    has_text = is_pdf_text_extractable(file_path)
    ocr_available = is_ocrmypdf_available()

    try:
        result = ingest_pdf(file_path, case_id, doc_id)

        if not has_text and not ocr_available:
            result["warning_ar"] = "الملف قد يحتوي على صور فقط. يُنصح بتثبيت ocrmypdf للتعرف على النص"
            result["warning_en"] = "File may be image-only. Consider installing ocrmypdf for text recognition"
            result["ocr_instructions"] = get_ocr_instructions()

        try:
            get_or_create_summary(case_id, use_openai=False)
        except Exception:
            pass

        return {
            "success": True,
            "message_ar": "تم رفع الملف وفهرسته بنجاح",
            "message_en": "File uploaded and indexed successfully",
            "result": result,
            "has_extractable_text": has_text,
            "timestamp": datetime.utcnow().isoformat(),
        }

    except Exception as e:
        if os.path.exists(file_path):
            os.remove(file_path)

        raise HTTPException(
            status_code=500,
            detail={
                "error_ar": "فشل في معالجة الملف",
                "error_en": f"Failed to process file: {str(e)}",
                "code": "INGEST_FAILED",
            },
        )


@router.post("/reindex")
async def reindex(
    body: Optional[ReindexRequest] = None,
    x_role: Optional[str] = Header(None, description="User role: must be admin"),
):
    """
    Reindex documents in ChromaDB.
    If case_id is provided, only reindex that case.
    Otherwise, reindex all cases.
    """
    require_admin(x_role)

    case_id = body.case_id if body else None

    try:
        if case_id:
            result = ingest_case_folder(case_id)
            try:
                get_or_create_summary(case_id, use_openai=False)
            except Exception:
                pass
            return {
                "success": True,
                "message_ar": f"تم إعادة فهرسة القضية {case_id}",
                "message_en": f"Case {case_id} reindexed successfully",
                "result": result,
                "timestamp": datetime.utcnow().isoformat(),
            }

        result = reindex_all_cases()
        try:
            for cid in get_all_case_ids():
                get_or_create_summary(cid, use_openai=False)
        except Exception:
            pass
        return {
            "success": True,
            "message_ar": "تم إعادة فهرسة جميع القضايا",
            "message_en": "All cases reindexed successfully",
            "result": result,
            "timestamp": datetime.utcnow().isoformat(),
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={
                "error_ar": "فشل في إعادة الفهرسة",
                "error_en": f"Reindex failed: {str(e)}",
                "code": "REINDEX_FAILED",
            },
        )


@router.get("/stats")
async def get_stats(
    x_role: Optional[str] = Header(None, description="User role"),
):
    require_admin(x_role)

    case_ids = get_all_case_ids()
    total_docs = 0
    cases_info = []

    for case_id in case_ids:
        docs = get_case_documents(case_id)
        total_docs += len(docs)
        cases_info.append({
            "case_id": case_id,
            "document_count": len(docs),
        })

    return {
        "total_cases": len(case_ids),
        "total_documents": total_docs,
        "cases": cases_info,
        "openai_configured": settings.use_openai,
        "ocr_available": is_ocrmypdf_available(),
        "storage_path": settings.cases_storage_dir,
        "chroma_path": settings.chroma_persist_dir,
    }


@router.delete("/cases/{case_id}")
async def delete_case(
    case_id: str,
    x_role: Optional[str] = Header(None, description="User role: must be admin"),
):
    require_admin(x_role)

    case_dir = os.path.join(settings.cases_storage_dir, case_id)

    if not os.path.exists(case_dir):
        raise HTTPException(
            status_code=404,
            detail={
                "error_ar": "القضية غير موجودة",
                "error_en": f"Case {case_id} not found",
            },
        )

    try:
        shutil.rmtree(case_dir)
        return {
            "success": True,
            "message_ar": f"تم حذف القضية {case_id}",
            "message_en": f"Case {case_id} deleted",
            "note": "Run reindex to clean up vector store",
        }

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={
                "error_ar": "فشل في حذف القضية",
                "error_en": f"Failed to delete case: {str(e)}",
            },
        )
