from fastapi import APIRouter
from datetime import datetime

from app.core.config import settings
from app.core.logging import get_logger
from app.models.schemas.response_schema import HealthResponse
from app.services.storage.mongodb import mongodb_service
from app.services.embeddings.vector_store import vector_store_service
from app.services.llm.groq_client import groq_client

logger = get_logger(__name__)

router = APIRouter(tags=["Health"])


@router.get("/health", response_model=HealthResponse)
async def health_check():
    services = {}
    
    try:
        if mongodb_service.is_connected:
            services["mongodb"] = "connected"
        else:
            services["mongodb"] = "disconnected"
    except Exception as e:
        services["mongodb"] = f"error: {str(e)}"
    
    try:
        if vector_store_service._initialized:
            stats = vector_store_service.get_stats()
            services["vector_store"] = f"ready ({stats['documents_indexed']} docs indexed)"
        else:
            services["vector_store"] = "not initialized"
    except Exception as e:
        services["vector_store"] = f"error: {str(e)}"
    
    try:
        if groq_client.is_available():
            services["llm"] = f"available ({settings.GROQ_MODEL})"
        else:
            services["llm"] = "not initialized"
    except Exception as e:
        services["llm"] = f"error: {str(e)}"
    
    all_healthy = all(
        "error" not in s and "disconnected" not in s
        for s in services.values()
    )
    
    return HealthResponse(
        status="healthy" if all_healthy else "degraded",
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
        services=services,
        timestamp=datetime.utcnow()
    )


@router.get("/")
async def root():
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/health"
    }
