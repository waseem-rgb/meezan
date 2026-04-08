"""
Meezan Configuration Module
Central configuration management using pydantic + os.getenv
Arabic-Only System Design
"""

import os
from typing import Optional, List
from pydantic import BaseModel

# Load .env file from backend directory
from dotenv import load_dotenv
load_dotenv()


# ===========================================
# LANGUAGE CONFIGURATION - ARABIC ONLY
# ===========================================
DEFAULT_LANGUAGE = "ar"
SUPPORTED_LANGUAGES = ["ar"]  # Arabic only mode
FORCE_ARABIC_ONLY = True


def get_default_language() -> str:
    """Get the default system language (Arabic only)"""
    return "ar"


def is_valid_language(lang: str) -> bool:
    """Check if language is supported - Arabic only"""
    return lang == "ar"


class Settings(BaseModel):
    """Application settings loaded from environment variables"""
    
    # Demo Mode - Arabic Only
    demo_ar_only: bool = True
    demo_mode: bool = True
    
    # OpenAI Configuration
    openai_api_key: Optional[str] = None
    openai_embedding_model: str = "text-embedding-ada-002"
    openai_chat_model: str = "gpt-4o-mini"
    use_openai_embeddings: bool = False
    use_openai_chat: bool = False
    
    # Backend Configuration
    backend_host: str = "0.0.0.0"
    backend_port: int = 8010
    debug: bool = True
    
    # ChromaDB Configuration
    chroma_persist_dir: str = "./app/storage/chroma"
    chroma_collection_name: str = "meezan_cases"
    
    # PDF Storage
    cases_storage_dir: str = "./app/storage/cases"
    
    # RAG Configuration
    chunk_size: int = 900
    chunk_overlap: int = 200
    top_k_retrieval: int = 10
    enable_similar_cases: bool = False

    # OCR fallback
    enable_ocr_fallback: bool = False
    ocr_language: str = "ara+eng"
    
    # Language Configuration - Arabic Only
    default_language: str = "ar"
    supported_languages: List[str] = ["ar"]
    
    # Frontend Configuration
    frontend_url: str = "http://localhost:3010"
    
    # ===========================================
    # TIMEOUT CONFIGURATION (Critical for stability)
    # ===========================================
    pdf_parse_timeout_s: float = 30.0
    retrieval_timeout_s: float = 8.0
    llm_timeout_s: float = 15.0
    total_request_timeout_s: float = 30.0
    
    # Summary cache settings
    summary_cache_enabled: bool = True
    summary_cache_ttl_hours: int = 24
    
    @property
    def use_openai(self) -> bool:
        """Check if OpenAI is configured and available"""
        return bool(self.use_openai_chat and self.openai_api_key and self.openai_api_key.startswith("sk-"))
    
    @property
    def embedding_dimension(self) -> int:
        """Get embedding dimension based on model"""
        if self.use_openai:
            return 1536  # OpenAI ada-002
        return 384  # sentence-transformers multilingual


# Singleton settings instance
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Get settings instance loaded from environment variables"""
    global _settings
    if _settings is None:
        _settings = Settings(
            demo_ar_only=os.getenv("DEMO_AR_ONLY", "true").lower() == "true",
            demo_mode=os.getenv("DEMO_MODE", "true").lower() == "true",
            openai_api_key=os.getenv("OPENAI_API_KEY"),
            openai_embedding_model=os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-ada-002"),
            openai_chat_model=os.getenv("OPENAI_CHAT_MODEL", "gpt-4o-mini"),
            use_openai_embeddings=os.getenv("USE_OPENAI_EMBEDDINGS", "false").lower() == "true",
            use_openai_chat=os.getenv("USE_OPENAI_CHAT", "false").lower() == "true",
            backend_host=os.getenv("BACKEND_HOST", "0.0.0.0"),
            backend_port=int(os.getenv("BACKEND_PORT", "8015")),
            debug=os.getenv("DEBUG", "true").lower() == "true",
            chroma_persist_dir=os.getenv("CHROMA_PERSIST_DIR", "./app/storage/chroma"),
            chroma_collection_name=os.getenv("CHROMA_COLLECTION_NAME", "meezan_cases"),
            cases_storage_dir=os.getenv("CASES_STORAGE_DIR", "./app/storage/cases"),
            chunk_size=int(os.getenv("CHUNK_SIZE", "900")),
            chunk_overlap=int(os.getenv("CHUNK_OVERLAP", "200")),
            top_k_retrieval=int(os.getenv("TOP_K_RETRIEVAL", "10")),
            enable_similar_cases=os.getenv("ENABLE_SIMILAR_CASES", "false").lower() == "true",
            enable_ocr_fallback=os.getenv("ENABLE_OCR_FALLBACK", "false").lower() == "true",
            ocr_language=os.getenv("OCR_LANGUAGE", "ara+eng"),
            frontend_url=os.getenv("FRONTEND_URL", "http://localhost:3000"),
            pdf_parse_timeout_s=float(os.getenv("PDF_PARSE_TIMEOUT_S", "30.0")),
            retrieval_timeout_s=float(os.getenv("RETRIEVAL_TIMEOUT_S", "8.0")),
            llm_timeout_s=float(os.getenv("LLM_TIMEOUT_S", "15.0")),
            total_request_timeout_s=float(os.getenv("TOTAL_REQUEST_TIMEOUT_S", "30.0")),
            summary_cache_enabled=os.getenv("SUMMARY_CACHE_ENABLED", "true").lower() == "true",
            summary_cache_ttl_hours=int(os.getenv("SUMMARY_CACHE_TTL_HOURS", "24")),
        )
    return _settings


# ===========================================
# RESPONSE SCHEMAS - ARABIC ONLY
# ===========================================

# Summary output schema (EXACT)
SUMMARY_RESPONSE_SCHEMA = {
    "type": "object",
    "required": ["case_title", "verified_facts", "plaintiff_requests", "defendant_defenses", 
                 "key_dates_procedures", "outcome_status", "missing_from_file"],
    "properties": {
        "case_title": {"type": ["string", "null"]},
        "verified_facts": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["fact", "citations"],
                "properties": {
                    "fact": {"type": "string"},
                    "citations": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "required": ["doc_id", "page", "chunk_id"],
                            "properties": {
                                "doc_id": {"type": "string"},
                                "page": {"type": "integer"},
                                "chunk_id": {"type": "string"}
                            }
                        }
                    }
                }
            }
        },
        "plaintiff_requests": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["request", "citations"],
                "properties": {
                    "request": {"type": "string"},
                    "citations": {"type": "array"}
                }
            }
        },
        "defendant_defenses": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["defense", "citations"],
                "properties": {
                    "defense": {"type": "string"},
                    "citations": {"type": "array"}
                }
            }
        },
        "key_dates_procedures": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["item", "citations"],
                "properties": {
                    "item": {"type": "string"},
                    "citations": {"type": "array"}
                }
            }
        },
        "outcome_status": {
            "type": "object",
            "required": ["text", "citations"],
            "properties": {
                "text": {"type": "string"},
                "citations": {"type": "array"}
            }
        },
        "missing_from_file": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["missing", "why_it_matters"],
                "properties": {
                    "missing": {"type": "string"},
                    "why_it_matters": {"type": "string"}
                }
            }
        }
    }
}

# QA output schema (EXACT)
QA_RESPONSE_SCHEMA = {
    "type": "object",
    "required": ["answer", "citations", "not_found", "followups"],
    "properties": {
        "answer": {"type": "string"},
        "citations": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["doc_id", "page", "chunk_id"],
                "properties": {
                    "doc_id": {"type": "string"},
                    "page": {"type": "integer"},
                    "chunk_id": {"type": "string"}
                }
            }
        },
        "not_found": {"type": "boolean"},
        "followups": {
            "type": "array",
            "items": {"type": "string"}
        }
    }
}


# ===========================================
# ARABIC-ONLY MESSAGE CONSTANTS
# ===========================================

# No Evidence Policy Messages (Arabic Only)
NO_EVIDENCE_MESSAGE = "غير موجود في المستندات المتاحة"
EXTRACTION_FAILURE_MESSAGE = "تعذّر قراءة النص العربي من المستند"
SYSTEM_WELCOME_MESSAGE = "مرحباً بك في نظام ميزان القضائي"


def get_insufficient_evidence_response() -> dict:
    """Get insufficient evidence response - Arabic only"""
    return {
        "answer": NO_EVIDENCE_MESSAGE,
        "citations": [],
        "not_found": True,
        "followups": [
            "هل يمكنك تحديد المستند الذي يحتوي على هذه المعلومة؟",
            "هل تريد البحث في قسم معين من الملف؟"
        ],
    }


def get_extraction_failure_response() -> dict:
    """Get extraction failure response - Arabic only"""
    return {
        "answer": EXTRACTION_FAILURE_MESSAGE,
        "citations": [],
        "not_found": True,
        "followups": [],
    }


# Timeout error response
def get_timeout_error_response(operation: str) -> dict:
    """Get timeout error response - Arabic only"""
    return {
        "error": True,
        "error_code": "TIMEOUT",
        "message": f"انتهت مهلة {operation}. يرجى المحاولة مرة أخرى.",
        "answer": "حدث خطأ أثناء المعالجة. يرجى المحاولة مرة أخرى.",
        "citations": [],
        "not_found": True,
        "followups": [],
    }
