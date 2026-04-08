"""
Health Check Endpoint
"""

from fastapi import APIRouter
from app.config import get_settings

router = APIRouter()
settings = get_settings()


@router.get("/health")
async def health_check():
    """System health check endpoint"""
    return {
        "status": "healthy",
        "status_ar": "النظام يعمل بشكل سليم",
        "components": {
            "api": "operational",
            "openai_configured": settings.use_openai,
            "demo_mode": settings.demo_mode
        }
    }


@router.get("/api/health")
async def health_check_api():
    """Alias for /health"""
    return await health_check()
