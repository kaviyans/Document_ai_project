from typing import Optional, List, Dict, Any

from app.core.constants import QueryIntent
from app.core.logging import get_logger
from app.services.query.router import query_router
from app.services.query.text_rag_service import text_rag_service
from app.services.query.excel_query_service import excel_query_service
from app.services.query.mixed_query_service import mixed_query_service, metadata_query_service
from app.models.schemas.query_schema import QueryRequest, QueryResponse

logger = get_logger(__name__)


class IntentRouterAgent:
    
    async def process_query(self, request: QueryRequest) -> QueryResponse:
        try:
            if request.force_intent:
                intent = request.force_intent
                intent_confidence = 1.0
            else:
                classification = await query_router.classify_intent(
                    query=request.query,
                    document_ids=request.document_ids
                )
                intent = classification["intent"]
                intent_confidence = classification["confidence"]
            
            logger.info(f"Processing query with intent: {intent} (confidence: {intent_confidence})")
            
            response = await self._route_query(
                intent=intent,
                request=request
            )
            
            return response
            
        except Exception as e:
            logger.error(f"Query processing failed: {str(e)}")
            return QueryResponse(
                success=False,
                answer=f"An error occurred while processing your query: {str(e)}",
                confidence="low",
                source="error"
            )
    
    async def _route_query(
        self,
        intent: QueryIntent,
        request: QueryRequest
    ) -> QueryResponse:
        
        if intent == QueryIntent.TEXT_DOCUMENT_QUERY:
            return await text_rag_service.query(
                query=request.query,
                document_ids=request.document_ids,
                top_k=request.max_results,
                include_reasoning=request.include_reasoning
            )
        
        elif intent == QueryIntent.EXCEL_QUERY:
            if not request.document_ids:
                return QueryResponse(
                    success=False,
                    answer="Please specify which document(s) to query for data operations.",
                    confidence="low",
                    source="error"
                )
            
            return await excel_query_service.query(
                query=request.query,
                document_ids=request.document_ids,
                include_reasoning=request.include_reasoning
            )
        
        elif intent == QueryIntent.MIXED_QUERY:
            return await mixed_query_service.query(
                query=request.query,
                document_ids=request.document_ids or [],
                include_reasoning=request.include_reasoning
            )
        
        elif intent == QueryIntent.METADATA_QUERY:
            return await metadata_query_service.query(
                query=request.query,
                document_ids=request.document_ids
            )
        
        else:
            return await text_rag_service.query(
                query=request.query,
                document_ids=request.document_ids,
                include_reasoning=request.include_reasoning
            )



intent_router_agent = IntentRouterAgent()


async def get_intent_router_agent() -> IntentRouterAgent:
    return intent_router_agent
