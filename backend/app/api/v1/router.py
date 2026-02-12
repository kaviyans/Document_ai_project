from fastapi import APIRouter

from app.api.v1.routes import upload, query, documents, health

api_router = APIRouter()

api_router.include_router(health.router)
api_router.include_router(upload.router)
api_router.include_router(query.router)
api_router.include_router(documents.router)
