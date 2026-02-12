from fastapi import APIRouter, UploadFile, File, HTTPException, status, BackgroundTasks
from typing import Optional

from app.core.security import validate_upload, security_validator
from app.core.constants import DocumentStatus, STRUCTURED_FILE_TYPES
from app.core.logging import get_logger
from app.models.mongo.document_model import DocumentModel, DocumentMetadata
from app.models.schemas.upload_schema import (
    UploadResponse, DocumentInfo, ProcessingStatusResponse
)
from app.services.storage.mongodb import mongodb_service
from app.services.storage.file_storage import file_storage_service
from app.background.tasks import process_document_task

logger = get_logger(__name__)

router = APIRouter(prefix="/upload", tags=["Upload"])


@router.post("", response_model=UploadResponse)
async def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...)
):
    try:
        sanitized_name, file_type = await validate_upload(file)
        
        content = await file.read()
        await file.seek(0)
        
        file_hash = security_validator.compute_file_hash(content)
        
        existing_doc = await mongodb_service.get_document_by_hash(file_hash)
        if existing_doc:
            return UploadResponse(
                success=True,
                message="Document already exists",
                document_id=str(existing_doc.id),
                filename=existing_doc.filename,
                file_type=existing_doc.file_type,
                file_size=existing_doc.file_size,
                status=existing_doc.status
            )
        
        storage_path, file_size = await file_storage_service.save_file(
            file=file,
            file_type=file_type,
            original_filename=sanitized_name
        )
        
        document = DocumentModel(
            filename=sanitized_name,
            original_filename=file.filename,
            file_type=file_type,
            file_size=file_size,
            file_hash=file_hash,
            mime_type=file.content_type or "application/octet-stream",
            storage_path=storage_path,
            status=DocumentStatus.PENDING,
            is_structured=file_type in STRUCTURED_FILE_TYPES
        )
        
        document_id = await mongodb_service.create_document(document)
        
        background_tasks.add_task(
            process_document_task,
            document_id=document_id,
            file_path=storage_path,
            file_type=file_type
        )
        
        logger.info(f"Document uploaded successfully: {document_id}")
        
        return UploadResponse(
            success=True,
            message="Document uploaded successfully. Processing started.",
            document_id=document_id,
            filename=sanitized_name,
            file_type=file_type,
            file_size=file_size,
            status=DocumentStatus.PROCESSING
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Upload failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Upload failed: {str(e)}"
        )


@router.get("/status/{document_id}", response_model=ProcessingStatusResponse)
async def get_processing_status(document_id: str):
    try:
        document = await mongodb_service.get_document(document_id)
        
        if not document:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )
        
        return ProcessingStatusResponse(
            document_id=document_id,
            status=document.status,
            error_message=document.error_message
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Status check failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )
