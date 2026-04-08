"""
Meezan RAG Schema Definitions
Strict response schemas for grounded assistant responses
"""

from typing import List, Optional, Literal
from pydantic import BaseModel, Field


class Citation(BaseModel):
    """Citation reference to source document"""
    doc_id: str = Field(..., description="Document identifier")
    page: int = Field(..., description="Page number in document")
    chunk_id: Optional[str] = Field(None, description="Unique chunk identifier")
    quote_ar: Optional[str] = Field(None, description="Original Arabic quote from document")
    quote_en: Optional[str] = Field(None, description="English translation of quote")


class RAGResponse(BaseModel):
    """Strict grounded response schema - Arabic first"""
    answer_ar: str = Field(..., description="الإجابة باللغة العربية")
    answer_en: str = Field(..., description="Answer in English")
    citations: List[Citation] = Field(default_factory=list, description="Source citations")
    confidence: Literal["low", "medium", "high"] = Field(..., description="Confidence level")
    refusal_reason: Optional[str] = Field(None, description="Reason if evidence insufficient")


class ChatRequest(BaseModel):
    """Chat request from frontend (standardized)"""
    case_id: Optional[str] = Field(None, description="Case identifier")
    question: Optional[str] = Field(None, description="User question")
    message: Optional[str] = Field(None, description="Legacy user message")
    lang: Literal["ar", "en"] = Field("ar", description="Preferred response language")


class ChatMessage(BaseModel):
    """Chat message for history"""
    role: Literal["user", "assistant"] = Field(..., description="Message role")
    content: str = Field(..., description="Message content")
    citations: List[Citation] = Field(default_factory=list)
    timestamp: str = Field(..., description="ISO timestamp")


class CaseDocument(BaseModel):
    """Case document metadata"""
    doc_id: str
    case_id: str
    filename: str
    page_count: int
    uploaded_at: str
    file_path: str


class CaseChunk(BaseModel):
    """Individual text chunk from a case document"""
    chunk_id: str
    case_id: str
    doc_id: str
    page_number: int
    text_ar: str = Field(..., description="Original Arabic text")
    text_norm: str = Field(..., description="Normalized text for search")
    char_start: int
    char_end: int


class CaseSummary(BaseModel):
    """Structured case summary - UAE court format"""
    case_id: str
    case_number_ar: str = Field(..., description="رقم القضية")
    case_number_en: str = Field(..., description="Case Number")

    # Core sections - Arabic first
    facts_ar: str = Field("", description="الوقائع")
    facts_en: str = Field("", description="Facts")

    issues_ar: str = Field("", description="المسائل القانونية")
    issues_en: str = Field("", description="Legal Issues")

    holding_ar: str = Field("", description="الحكم")
    holding_en: str = Field("", description="Holding/Judgment")

    reasoning_ar: str = Field("", description="الأسباب والحيثيات")
    reasoning_en: str = Field("", description="Reasoning")

    # Additional sections
    parties_ar: str = Field("", description="أطراف الدعوى")
    parties_en: str = Field("", description="Parties")

    court_ar: str = Field("", description="المحكمة")
    court_en: str = Field("", description="Court")

    date_ar: str = Field("", description="تاريخ القضية")
    date_en: str = Field("", description="Case Date")

    exhibits: List[str] = Field(default_factory=list, description="المستندات والأدلة")
    timeline: List[dict] = Field(default_factory=list, description="الجدول الزمني")

    # Evidence citations for summary
    citations: List[Citation] = Field(default_factory=list)


class RetrievedChunk(BaseModel):
    """Chunk retrieved from vector search"""
    chunk_id: str
    case_id: str
    doc_id: str
    page_number: int
    text_ar: str
    text_norm: str
    score: float = Field(..., description="Similarity score")
    metadata: dict = Field(default_factory=dict)
