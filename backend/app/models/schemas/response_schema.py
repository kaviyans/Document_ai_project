from typing import Optional, Any, Dict, List
from pydantic import BaseModel
from datetime import datetime


class BaseResponse(BaseModel):
    
    success: bool
    message: str
    timestamp: datetime = datetime.utcnow()


class ErrorResponse(BaseModel):
    
    success: bool = False
    error: str
    detail: Optional[str] = None
    error_code: Optional[str] = None
    timestamp: datetime = datetime.utcnow()
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": False,
                "error": "File validation failed",
                "detail": "File type .exe is not supported",
                "error_code": "INVALID_FILE_TYPE",
                "timestamp": "2025-01-12T10:30:00Z"
            }
        }


class HealthResponse(BaseModel):
    
    status: str
    version: str
    environment: str
    services: Dict[str, str]
    timestamp: datetime = datetime.utcnow()
    
    class Config:
        json_schema_extra = {
            "example": {
                "status": "healthy",
                "version": "1.0.0",
                "environment": "production",
                "services": {
                    "mongodb": "connected",
                    "vector_store": "ready",
                    "llm": "available"
                },
                "timestamp": "2025-01-12T10:30:00Z"
            }
        }


class PaginatedResponse(BaseModel):
    
    items: List[Any]
    total: int
    page: int
    page_size: int
    total_pages: int
    has_next: bool
    has_prev: bool


class TaskResponse(BaseModel):
    
    task_id: str
    status: str
    message: str
    progress: Optional[float] = None
    result: Optional[Any] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "task_id": "task_abc123",
                "status": "processing",
                "message": "Document is being processed",
                "progress": 0.5
            }
        }
