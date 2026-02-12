from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field

from app.core.constants import FileType, DocumentStatus


class UploadResponse(BaseModel):
    
    success: bool
    message: str
    document_id: Optional[str] = None
    filename: Optional[str] = None
    file_type: Optional[FileType] = None
    file_size: Optional[int] = None
    status: Optional[DocumentStatus] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Document uploaded successfully",
                "document_id": "507f1f77bcf86cd799439011",
                "filename": "report.pdf",
                "file_type": "pdf",
                "file_size": 1024567,
                "status": "processing"
            }
        }


class DocumentInfo(BaseModel):
    
    id: str
    filename: str
    original_filename: str
    file_type: FileType
    file_size: int
    status: DocumentStatus
    is_structured: bool
    
    page_count: Optional[int] = None
    word_count: Optional[int] = None
    row_count: Optional[int] = None
    column_count: Optional[int] = None
    column_names: Optional[List[str]] = None
    
    created_at: datetime
    processed_at: Optional[datetime] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "507f1f77bcf86cd799439011",
                "filename": "sales_data.xlsx",
                "original_filename": "Sales Data Q4 2025.xlsx",
                "file_type": "xlsx",
                "file_size": 2048000,
                "status": "completed",
                "is_structured": True,
                "row_count": 1500,
                "column_count": 12,
                "column_names": ["Date", "Product", "Revenue", "Cost", "Profit"],
                "created_at": "2025-01-12T10:30:00Z",
                "processed_at": "2025-01-12T10:30:15Z"
            }
        }


class DocumentListResponse(BaseModel):
    
    total: int
    documents: List[DocumentInfo]
    
    class Config:
        json_schema_extra = {
            "example": {
                "total": 5,
                "documents": []
            }
        }


class DeleteResponse(BaseModel):
    
    success: bool
    message: str
    document_id: str
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "message": "Document deleted successfully",
                "document_id": "507f1f77bcf86cd799439011"
            }
        }


class ProcessingStatusResponse(BaseModel):
    
    document_id: str
    status: DocumentStatus
    progress: Optional[float] = None
    error_message: Optional[str] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "document_id": "507f1f77bcf86cd799439011",
                "status": "processing",
                "progress": 0.75
            }
        }
