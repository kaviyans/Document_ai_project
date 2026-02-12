from fastapi import APIRouter, HTTPException, status, Query
from typing import Optional, List

from app.core.logging import get_logger
from app.core.constants import DocumentStatus
from app.models.schemas.upload_schema import (
    DocumentInfo, DocumentListResponse, DeleteResponse
)
from app.services.storage.mongodb import mongodb_service
from app.services.storage.file_storage import file_storage_service
from app.services.embeddings.vector_store import vector_store_service
from app.services.query.excel_query_service import excel_query_service

logger = get_logger(__name__)

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.get("", response_model=DocumentListResponse)
async def list_documents(
    status_filter: Optional[DocumentStatus] = Query(None, alias="status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500)
):
    try:
        documents = await mongodb_service.get_all_documents(
            status=status_filter,
            skip=skip,
            limit=limit
        )
        
        total = await mongodb_service.count_documents(status=status_filter)
        
        doc_infos = []
        for doc in documents:
            doc_info = DocumentInfo(
                id=str(doc.id),
                filename=doc.filename,
                original_filename=doc.original_filename,
                file_type=doc.file_type,
                file_size=doc.file_size,
                status=doc.status,
                is_structured=doc.is_structured,
                page_count=doc.metadata.page_count if doc.metadata else None,
                word_count=doc.metadata.word_count if doc.metadata else None,
                row_count=doc.metadata.row_count if doc.metadata else None,
                column_count=doc.metadata.column_count if doc.metadata else None,
                column_names=doc.metadata.column_names if doc.metadata else None,
                created_at=doc.created_at,
                processed_at=doc.processed_at
            )
            doc_infos.append(doc_info)
        
        return DocumentListResponse(
            total=total,
            documents=doc_infos
        )
        
    except Exception as e:
        logger.error(f"Failed to list documents: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get("/{document_id}", response_model=DocumentInfo)
async def get_document(document_id: str):
    try:
        doc = await mongodb_service.get_document(document_id)
        
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )
        
        return DocumentInfo(
            id=str(doc.id),
            filename=doc.filename,
            original_filename=doc.original_filename,
            file_type=doc.file_type,
            file_size=doc.file_size,
            status=doc.status,
            is_structured=doc.is_structured,
            page_count=doc.metadata.page_count if doc.metadata else None,
            word_count=doc.metadata.word_count if doc.metadata else None,
            row_count=doc.metadata.row_count if doc.metadata else None,
            column_count=doc.metadata.column_count if doc.metadata else None,
            column_names=doc.metadata.column_names if doc.metadata else None,
            created_at=doc.created_at,
            processed_at=doc.processed_at
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get document: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.delete("/{document_id}", response_model=DeleteResponse)
async def delete_document(document_id: str):
    try:
        doc = await mongodb_service.get_document(document_id)
        
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )
        
        if doc.storage_path:
            await file_storage_service.delete_file(doc.storage_path)
        
        await vector_store_service.delete_document(document_id)
        
        await file_storage_service.delete_dataframe_cache(document_id)
        
        excel_query_service.clear_cache(document_id)
        
        deleted = await mongodb_service.delete_document(document_id)
        
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to delete document from database"
            )
        
        logger.info(f"Document deleted: {document_id}")
        
        return DeleteResponse(
            success=True,
            message="Document deleted successfully",
            document_id=document_id
        )
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete document: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )


@router.get("/{document_id}/preview")
async def get_document_preview(
    document_id: str,
    rows: int = Query(10, ge=1, le=100)
):
    try:
        doc = await mongodb_service.get_document(document_id)
        
        if not doc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Document not found"
            )
        
        if doc.is_structured:
            from app.services.query.excel_query_service import excel_query_service
            
            dataframes = await excel_query_service._load_dataframes([document_id])
            if document_id in dataframes:
                df = dataframes[document_id]
                preview = df.head(rows).to_dict(orient='records')
                return {
                    "type": "structured",
                    "columns": df.columns.tolist(),
                    "row_count": len(df),
                    "preview": preview
                }
        else:
            chunks = await mongodb_service.get_chunks_by_document(document_id)
            if chunks:
                preview_text = "\n\n".join(c.content[:500] for c in chunks[:3])
                return {
                    "type": "text",
                    "chunk_count": len(chunks),
                    "preview": preview_text
                }
        
        return {
            "type": "unknown",
            "preview": "No preview available"
        }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get preview: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(e)
        )
