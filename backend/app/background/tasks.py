import asyncio
from typing import Optional

from app.core.constants import DocumentStatus, FileType, STRUCTURED_FILE_TYPES
from app.core.logging import get_logger
from app.services.storage.mongodb import mongodb_service
from app.services.storage.file_storage import file_storage_service
from app.services.embeddings.embedder import embedding_service
from app.services.embeddings.vector_store import vector_store_service
from app.services.ingestion.pdf_loader import PDFLoader
from app.services.ingestion.docx_loader import DOCXLoader
from app.services.ingestion.text_loader import TextLoader
from app.services.ingestion.csv_loader import CSVLoader
from app.services.ingestion.excel_loader import ExcelLoader
from app.models.mongo.document_model import DocumentMetadata, ChunkModel

logger = get_logger(__name__)


async def process_document_task(
    document_id: str,
    file_path: str,
    file_type: FileType
):
    logger.info(f"Starting document processing: {document_id}")
    
    try:
        await mongodb_service.update_document_status(
            document_id,
            DocumentStatus.PROCESSING
        )
        
        if file_type in STRUCTURED_FILE_TYPES:
            await _process_structured_document(document_id, file_path, file_type)
        else:
            await _process_text_document(document_id, file_path, file_type)
        
        logger.info(f"Document processing completed: {document_id}")
        
    except Exception as e:
        logger.error(f"Document processing failed for {document_id}: {str(e)}")
        await mongodb_service.update_document_status(
            document_id,
            DocumentStatus.FAILED,
            error_message=str(e)
        )


async def _process_text_document(
    document_id: str,
    file_path: str,
    file_type: FileType
):
    
    if file_type == FileType.PDF:
        loader = PDFLoader()
    elif file_type == FileType.DOCX:
        loader = DOCXLoader()
    else:  # TXT
        loader = TextLoader()
    
    result = await loader.load(file_path)
    
    if not result.success:
        raise Exception(result.error_message or "Failed to load document")
    
    metadata = DocumentMetadata(
        page_count=result.metadata.get("page_count"),
        word_count=result.metadata.get("word_count"),
        author=result.metadata.get("author"),
        title=result.metadata.get("title"),
        subject=result.metadata.get("subject")
    )
    
    if not embedding_service._initialized:
        await embedding_service.initialize()
    
    from langchain_core.documents import Document
    
    documents = []
    chunks_to_save = []
    
    for i, content in enumerate(result.contents):
        text_chunks = embedding_service.split_text(content.text)
        
        for j, chunk_text in enumerate(text_chunks):
            chunk_metadata = {
                "document_id": document_id,
                "chunk_index": len(documents),
                "page_number": content.page_number,
                "section": content.section,
                **content.metadata
            }
            
            documents.append(Document(
                page_content=chunk_text,
                metadata=chunk_metadata
            ))
            
            chunks_to_save.append(ChunkModel(
                document_id=document_id,
                chunk_index=len(chunks_to_save),
                content=chunk_text,
                page_number=content.page_number,
                section=content.section,
                metadata=chunk_metadata
            ))
    
    if chunks_to_save:
        await mongodb_service.save_chunks(chunks_to_save)
    
    if documents:
        await vector_store_service.initialize()
        await vector_store_service.add_documents(document_id, documents)
    
    await mongodb_service.update_document(
        document_id,
        {
            "metadata": metadata.model_dump(),
            "chunk_count": len(documents),
            "status": DocumentStatus.COMPLETED.value
        }
    )
    
    await mongodb_service.update_document_status(
        document_id,
        DocumentStatus.COMPLETED
    )


async def _process_structured_document(
    document_id: str,
    file_path: str,
    file_type: FileType
):
    
    if file_type == FileType.CSV:
        loader = CSVLoader()
        df_result = await loader.load_dataframe(file_path)
    else:  # Excel
        loader = ExcelLoader()
        excel_result = await loader.load_excel(file_path)
        df_result = type('obj', (object,), {
            'success': excel_result.success,
            'dataframe': excel_result.primary_dataframe,
            'metadata': excel_result.metadata,
            'error_message': excel_result.error_message
        })()
    
    if not df_result.success:
        raise Exception(df_result.error_message or "Failed to load structured data")
    
    df = df_result.dataframe
    
    cache_path = await file_storage_service.save_dataframe(df, document_id)
    
    metadata = DocumentMetadata(
        row_count=len(df),
        column_count=len(df.columns),
        column_names=df.columns.tolist(),
        data_types={col: str(df[col].dtype) for col in df.columns},
        sheet_names=df_result.metadata.get("sheet_names")
    )
    
    text_result = await loader.load(file_path)
    
    if text_result.success and text_result.contents:
        if not embedding_service._initialized:
            await embedding_service.initialize()
        
        from langchain_core.documents import Document
        
        documents = []
        for content in text_result.contents:
            documents.append(Document(
                page_content=content.text,
                metadata={
                    "document_id": document_id,
                    "section": content.section,
                    "type": "structured_schema"
                }
            ))
        
        await vector_store_service.initialize()
        await vector_store_service.add_documents(document_id, documents)
    
    await mongodb_service.update_document(
        document_id,
        {
            "metadata": metadata.model_dump(),
            "dataframe_path": cache_path,
            "status": DocumentStatus.COMPLETED.value
        }
    )
    
    await mongodb_service.update_document_status(
        document_id,
        DocumentStatus.COMPLETED
    )
