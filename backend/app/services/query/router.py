from typing import Optional, List, Dict, Any
import re

from app.core.constants import QueryIntent, EXCEL_KEYWORDS, TEXT_KEYWORDS, STRUCTURED_FILE_TYPES
from app.core.logging import get_logger
from app.services.llm.groq_client import groq_client
from app.services.storage.mongodb import mongodb_service

logger = get_logger(__name__)


class QueryRouter:
    
    def __init__(self):
        self._keyword_patterns = self._compile_patterns()
    
    def _compile_patterns(self) -> Dict[str, re.Pattern]:
        return {
            "excel": re.compile(
                r'\b(' + '|'.join(EXCEL_KEYWORDS) + r')\b',
                re.IGNORECASE
            ),
            "text": re.compile(
                r'\b(' + '|'.join(TEXT_KEYWORDS) + r')\b',
                re.IGNORECASE
            ),
            "metadata": re.compile(
                r'\b(file\s*name|file\s*size|file\s*type|uploaded|document\s*info)\b',
                re.IGNORECASE
            )
        }
    
    async def classify_intent(
        self,
        query: str,
        document_ids: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        try:
            keyword_result = self._keyword_classification(query)
            
            doc_info = await self._get_document_context(document_ids)
            
            adjusted_result = self._adjust_for_documents(keyword_result, doc_info)
            
            if adjusted_result["confidence"] < 0.7:
                llm_result = await self._llm_classification(query, doc_info)
                
                if llm_result["confidence"] > adjusted_result["confidence"]:
                    adjusted_result = llm_result
            
            logger.info(f"Query classified as: {adjusted_result['intent']} (confidence: {adjusted_result['confidence']})")
            return adjusted_result
            
        except Exception as e:
            logger.error(f"Intent classification failed: {str(e)}")
            return {
                "intent": QueryIntent.TEXT_DOCUMENT_QUERY,
                "confidence": 0.5,
                "reasoning": f"Classification error, defaulting to text query: {str(e)}"
            }
    
    def _keyword_classification(self, query: str) -> Dict[str, Any]:
        excel_matches = len(self._keyword_patterns["excel"].findall(query))
        text_matches = len(self._keyword_patterns["text"].findall(query))
        metadata_matches = len(self._keyword_patterns["metadata"].findall(query))
        
        total_matches = excel_matches + text_matches + metadata_matches + 1
        
        if metadata_matches > 0 and metadata_matches >= excel_matches and metadata_matches >= text_matches:
            return {
                "intent": QueryIntent.METADATA_QUERY,
                "confidence": min(0.9, 0.5 + metadata_matches * 0.2),
                "reasoning": f"Found {metadata_matches} metadata keywords"
            }
        
        if excel_matches > text_matches:
            return {
                "intent": QueryIntent.EXCEL_QUERY,
                "confidence": min(0.9, 0.4 + excel_matches * 0.15),
                "reasoning": f"Found {excel_matches} data/calculation keywords"
            }
        
        if text_matches > excel_matches:
            return {
                "intent": QueryIntent.TEXT_DOCUMENT_QUERY,
                "confidence": min(0.9, 0.4 + text_matches * 0.15),
                "reasoning": f"Found {text_matches} text/content keywords"
            }
        
        if excel_matches > 0 and text_matches > 0:
            return {
                "intent": QueryIntent.MIXED_QUERY,
                "confidence": 0.6,
                "reasoning": f"Found both data ({excel_matches}) and text ({text_matches}) keywords"
            }
        
        return {
            "intent": QueryIntent.TEXT_DOCUMENT_QUERY,
            "confidence": 0.4,
            "reasoning": "No strong keyword signals, defaulting to text query"
        }
    
    async def _get_document_context(self, document_ids: Optional[List[str]] = None) -> Dict[str, Any]:
        context = {
            "has_text_documents": False,
            "has_structured_documents": False,
            "text_documents": [],
            "structured_documents": [],
            "document_summary": ""
        }
        
        try:
            if document_ids:
                for doc_id in document_ids:
                    doc = await mongodb_service.get_document(doc_id)
                    if doc:
                        if doc.is_structured:
                            context["has_structured_documents"] = True
                            context["structured_documents"].append({
                                "id": doc_id,
                                "filename": doc.filename,
                                "columns": doc.metadata.column_names or []
                            })
                        else:
                            context["has_text_documents"] = True
                            context["text_documents"].append({
                                "id": doc_id,
                                "filename": doc.filename,
                                "type": doc.file_type.value
                            })
            else:
                documents = await mongodb_service.get_all_documents()
                for doc in documents:
                    if doc.is_structured:
                        context["has_structured_documents"] = True
                        context["structured_documents"].append({
                            "id": str(doc.id),
                            "filename": doc.filename,
                            "columns": doc.metadata.column_names or []
                        })
                    else:
                        context["has_text_documents"] = True
                        context["text_documents"].append({
                            "id": str(doc.id),
                            "filename": doc.filename,
                            "type": doc.file_type.value
                        })
            
            summary_parts = []
            if context["text_documents"]:
                summary_parts.append(f"Text documents: {[d['filename'] for d in context['text_documents']]}")
            if context["structured_documents"]:
                for sd in context["structured_documents"]:
                    summary_parts.append(f"Structured data ({sd['filename']}): columns = {sd['columns']}")
            
            context["document_summary"] = "\n".join(summary_parts) if summary_parts else "No documents available"
            
        except Exception as e:
            logger.warning(f"Failed to get document context: {str(e)}")
        
        return context
    
    def _adjust_for_documents(self, result: Dict[str, Any], doc_info: Dict[str, Any]) -> Dict[str, Any]:
        intent = result["intent"]
        
        if intent == QueryIntent.EXCEL_QUERY and not doc_info["has_structured_documents"]:
            if doc_info["has_text_documents"]:
                return {
                    "intent": QueryIntent.TEXT_DOCUMENT_QUERY,
                    "confidence": result["confidence"] * 0.8,
                    "reasoning": "Adjusted to text query - no structured data available"
                }
        
        if intent == QueryIntent.TEXT_DOCUMENT_QUERY and not doc_info["has_text_documents"]:
            if doc_info["has_structured_documents"]:
                return {
                    "intent": QueryIntent.EXCEL_QUERY,
                    "confidence": result["confidence"] * 0.7,
                    "reasoning": "Adjusted to excel query - only structured data available"
                }
        
        return result
    
    async def _llm_classification(self, query: str, doc_info: Dict[str, Any]) -> Dict[str, Any]:
        try:
            result = await groq_client.classify_intent(query, doc_info["document_summary"])
            
            intent_map = {
                "text_document_query": QueryIntent.TEXT_DOCUMENT_QUERY,
                "excel_query": QueryIntent.EXCEL_QUERY,
                "mixed_query": QueryIntent.MIXED_QUERY,
                "metadata_query": QueryIntent.METADATA_QUERY
            }
            
            intent_str = result.get("intent", "text_document_query")
            return {
                "intent": intent_map.get(intent_str, QueryIntent.TEXT_DOCUMENT_QUERY),
                "confidence": result.get("confidence", 0.5),
                "reasoning": result.get("reasoning", "LLM classification")
            }
            
        except Exception as e:
            logger.warning(f"LLM classification failed: {str(e)}")
            return {
                "intent": QueryIntent.TEXT_DOCUMENT_QUERY,
                "confidence": 0.4,
                "reasoning": "LLM classification failed, using default"
            }


query_router = QueryRouter()


async def get_query_router() -> QueryRouter:
    return query_router
