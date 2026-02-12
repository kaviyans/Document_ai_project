from fastapi import APIRouter, HTTPException, status
from typing import Optional

from app.core.logging import get_logger
from app.core.security import security_validator
from app.models.schemas.query_schema import QueryRequest, QueryResponse
from app.agents.intent_router_agent import intent_router_agent

logger = get_logger(__name__)

router = APIRouter(prefix="/query", tags=["Query"])


@router.post("", response_model=QueryResponse)
async def query_documents(request: QueryRequest):
    try:
        sanitized_query = security_validator.sanitize_query(request.query)
        if not sanitized_query:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Query cannot be empty"
            )
        
        request.query = sanitized_query
        
        response = await intent_router_agent.process_query(request)
        
        return response
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Query failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Query processing failed: {str(e)}"
        )


@router.post("/text", response_model=QueryResponse)
async def query_text_documents(request: QueryRequest):
    from app.core.constants import QueryIntent
    
    request.force_intent = QueryIntent.TEXT_DOCUMENT_QUERY
    return await query_documents(request)


@router.post("/data", response_model=QueryResponse)
async def query_structured_data(request: QueryRequest):
    from app.core.constants import QueryIntent
    
    if not request.document_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="document_ids is required for data queries"
        )
    
    request.force_intent = QueryIntent.EXCEL_QUERY
    return await query_documents(request)
