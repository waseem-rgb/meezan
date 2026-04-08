"""
Meezan - UAE Judicial Case System
Main FastAPI Application
DEMO MODE: No authentication required for local development
"""

import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.api import health, cases, chat, admin, debug, translate, prompts

settings = get_settings()

DEMO_MODE = os.getenv("DEMO_MODE", "true").lower() == "true"

logging.basicConfig(level=logging.INFO)


@asynccontextmanager
async def lifespan(app: FastAPI):
    os.makedirs(settings.chroma_persist_dir, exist_ok=True)
    os.makedirs(settings.cases_storage_dir, exist_ok=True)
    print("🏛️  Meezan Judicial System Starting...")
    print(f"   DEMO_MODE: {DEMO_MODE}")
    print(f"   Using OpenAI: {settings.use_openai}")
    print(f"   ChromaDB Path: {settings.chroma_persist_dir}")
    if settings.use_openai_chat and not settings.openai_api_key:
        print("   OpenAI key missing: OPENAI_API_KEY not set")
    if not settings.use_openai_chat:
        print("   OpenAI chat disabled: set USE_OPENAI_CHAT=true to enable")
    yield
    print("🏛️  Meezan Judicial System Shutting Down...")


app = FastAPI(
    title="Meezan - UAE Judicial System",
    description="نظام ميزان القضائي للبحث والاسترجاع الذكي",
    version="1.0.0",
    lifespan=lifespan,
)

allowed_origins = [
    "http://localhost:3010",
    "http://127.0.0.1:3010",
    settings.frontend_url,
]

if DEMO_MODE:
    allowed_origins.extend([
        "http://localhost:*",
        "http://127.0.0.1:*",
    ])

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if DEMO_MODE else allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)

ROLE_PERMISSIONS = {
    "magistrate": {"view_case", "chat", "search"},
    "clerk": {"view_case", "chat", "search"},
    "admin": {"view_case", "search", "chat", "upload", "reindex", "manage"},
}

ENDPOINT_PERMISSIONS = {
    "/api/chat": "chat",
}


@app.middleware("http")
async def role_authorization_middleware(request: Request, call_next):
    path = request.url.path
    method = request.method

    if method == "OPTIONS":
        return await call_next(request)

    if not any(path.startswith(ep) for ep in ENDPOINT_PERMISSIONS.keys()):
        return await call_next(request)

    if DEMO_MODE:
        return await call_next(request)

    role = request.headers.get("x-role", "").lower()

    if not role:
        return JSONResponse(
            status_code=401,
            content={
                "error_ar": "الرجاء تسجيل الدخول",
                "error_en": "Please log in",
                "code": "UNAUTHORIZED",
            },
        )

    if role not in ROLE_PERMISSIONS:
        return JSONResponse(
            status_code=403,
            content={
                "error_ar": "صلاحية غير معروفة",
                "error_en": "Unknown role",
                "code": "INVALID_ROLE",
            },
        )

    for endpoint, permission in ENDPOINT_PERMISSIONS.items():
        if path.startswith(endpoint):
            if permission not in ROLE_PERMISSIONS[role]:
                return JSONResponse(
                    status_code=403,
                    content={
                        "error_ar": "ليس لديك صلاحية للوصول إلى هذه الخدمة",
                        "error_en": f"Role '{role}' does not have '{permission}' permission",
                        "code": "FORBIDDEN",
                    },
                )
            break

    return await call_next(request)


app.include_router(health.router, tags=["Health"])
app.include_router(cases.router, prefix="/api", tags=["Cases"])
app.include_router(chat.router, prefix="/api", tags=["Chat"])
app.include_router(translate.router, prefix="/api", tags=["Translate"])
app.include_router(admin.router, prefix="/api/admin", tags=["Admin"])
app.include_router(debug.router, tags=["Debug"])
app.include_router(prompts.router, tags=["Prompts"])


@app.get("/")
async def root():
    return {
        "system": "Meezan",
        "name_ar": "نظام ميزان القضائي",
        "name_en": "Meezan Judicial System",
        "version": "1.0.0",
        "status": "operational",
        "demo_mode": DEMO_MODE,
    }


@app.get("/api/debug")
async def debug_info():
    from app.rag.ingest import get_all_case_ids, get_collection

    try:
        collection = get_collection()
        chunk_count = collection.count()
    except Exception:
        chunk_count = 0

    case_ids = get_all_case_ids()

    return {
        "demo_mode": DEMO_MODE,
        "openai_configured": settings.use_openai,
        "total_cases": len(case_ids),
        "total_chunks": chunk_count,
        "cases": case_ids[:10],
        "storage_dir": settings.cases_storage_dir,
        "chroma_dir": settings.chroma_persist_dir,
    }
