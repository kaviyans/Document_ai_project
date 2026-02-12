from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime

from langchain_core.documents import Document

from app.core.constants import ConfidenceLevel, ERROR_MESSAGES
from app.core.logging import get_logger
from app.services.llm.groq_client import groq_client
from app.services.llm.prompts import RAG_SYSTEM_PROMPT, RAG_QUERY_PROMPT, NO_DATA_RESPONSE
from app.services.embeddings.vector_store import vector_store_service
from app.services.storage.mongodb import mongodb_service
from app.models.schemas.query_schema import QueryResponse, SourceReference, QueryMetadata

logger = get_logger(__name__)


class TextRAGService:
    
    def __init__(self):
        self.system_prompt = RAG_SYSTEM_PROMPT
    
    async def query(
        self,
        query: str,
        document_ids: Optional[List[str]] = None,
        top_k: int = 5,
        include_reasoning: bool = False
    ) -> QueryResponse:
        start_time = datetime.utcnow()
        
        try:
            retrieval_results = await self._retrieve_context(query, document_ids, top_k)
            
            if not retrieval_results:
                return self._create_no_data_response(document_ids, start_time)
            
            context, sources = await self._build_context(retrieval_results)
            
            answer, confidence = await self._generate_answer(query, context, include_reasoning)
            
            processing_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)
            
            return QueryResponse(
                success=True,
                answer=answer,
                confidence=confidence.value,
                source="text_document",
                sources=sources,
                reasoning_steps=self._extract_reasoning(answer) if include_reasoning else None,
                metadata=QueryMetadata(
                    intent="text_document_query",
                    documents_searched=document_ids or [],
                    processing_time_ms=processing_time,
                    model_used="groq"
                )
            )
            
        except Exception as e:
            logger.error(f"RAG query failed: {str(e)}")
            return QueryResponse(
                success=False,
                answer=f"Query processing failed: {str(e)}",
                confidence=ConfidenceLevel.LOW.value,
                source="error"
            )
    
    async def _retrieve_context(
        self,
        query: str,
        document_ids: Optional[List[str]],
        top_k: int
    ) -> List[Tuple[Document, float]]:
        try:
            results = await vector_store_service.search(
                query=query,
                document_ids=document_ids,
                top_k=top_k
            )
            
            logger.info(f"Retrieved {len(results)} chunks for query")
            return results
            
        except Exception as e:
            logger.error(f"Context retrieval failed: {str(e)}")
            return []
    
    async def _build_context(
        self,
        retrieval_results: List[Tuple[Document, float]]
    ) -> Tuple[str, List[SourceReference]]:
        context_parts = []
        sources = []
        seen_docs = set()
        
        for doc, score in retrieval_results:
            metadata = doc.metadata
            page_info = f" (Page {metadata.get('page_number', 'N/A')})" if 'page_number' in metadata else ""
            section_info = f" [{metadata.get('section', '')}]" if metadata.get('section') else ""
            
            context_entry = f"---\nSource{page_info}{section_info}:\n{doc.page_content}\n"
            context_parts.append(context_entry)
            
            doc_id = metadata.get('source_document_id', metadata.get('document_id', 'unknown'))
            
            if doc_id not in seen_docs:
                seen_docs.add(doc_id)
                
                doc_info = await mongodb_service.get_document(doc_id)
                doc_name = doc_info.filename if doc_info else "Unknown"
                doc_type = doc_info.file_type.value if doc_info else "unknown"
                
                sources.append(SourceReference(
                    document_id=doc_id,
                    document_name=doc_name,
                    source_type=doc_type,
                    page_number=metadata.get('page_number'),
                    section=metadata.get('section'),
                    excerpt=doc.page_content[:200] + "..." if len(doc.page_content) > 200 else doc.page_content
                ))
        
        context = "\n".join(context_parts)
        return context, sources
    
    async def _generate_answer(
        self,
        query: str,
        context: str,
        include_reasoning: bool
    ) -> Tuple[str, ConfidenceLevel]:
        try:
            prompt = RAG_QUERY_PROMPT.format(
                context=context,
                query=query
            )
            
            if include_reasoning:
                prompt += "\n\nPlease show your reasoning steps before providing the final answer."
            
            response = await groq_client.generate(
                prompt=prompt,
                system_prompt=self.system_prompt,
                temperature=0.1
            )
            
            confidence = self._assess_confidence(response, context)
            
            return response, confidence
            
        except Exception as e:
            logger.error(f"Answer generation failed: {str(e)}")
            raise
    
    def _assess_confidence(self, answer: str, context: str) -> ConfidenceLevel:
        low_confidence_phrases = [
            "not sure", "might be", "possibly", "unclear", "cannot find",
            "not present", "not available", "insufficient", "ambiguous"
        ]
        
        medium_confidence_phrases = [
            "appears to", "seems to", "likely", "probably", "based on limited"
        ]
        
        answer_lower = answer.lower()
        
        if "not present" in answer_lower or "not available" in answer_lower:
            return ConfidenceLevel.LOW
        
        if any(phrase in answer_lower for phrase in low_confidence_phrases):
            return ConfidenceLevel.LOW
        
        if any(phrase in answer_lower for phrase in medium_confidence_phrases):
            return ConfidenceLevel.MEDIUM
        
        answer_words = set(answer_lower.split())
        context_words = set(context.lower().split())
        overlap = len(answer_words.intersection(context_words)) / len(answer_words) if answer_words else 0
        
        if overlap > 0.3:
            return ConfidenceLevel.HIGH
        elif overlap > 0.15:
            return ConfidenceLevel.MEDIUM
        else:
            return ConfidenceLevel.LOW
    
    def _extract_reasoning(self, response: str) -> List[str]:
        steps = []
        
        import re
        step_pattern = r'(\d+[\.\)]\s*.*?)(?=\d+[\.\)]|$)'
        matches = re.findall(step_pattern, response, re.DOTALL)
        
        if matches:
            steps = [m.strip() for m in matches if m.strip()]
        else:
            sentences = response.split('. ')
            if len(sentences) > 1:
                steps = [s.strip() + '.' for s in sentences[:5] if s.strip()]
        
        return steps
    
    def _create_no_data_response(
        self,
        document_ids: Optional[List[str]],
        start_time: datetime
    ) -> QueryResponse:
        processing_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)
        
        return QueryResponse(
            success=True,
            answer=NO_DATA_RESPONSE,
            confidence=ConfidenceLevel.LOW.value,
            source="none",
            sources=[],
            metadata=QueryMetadata(
                intent="text_document_query",
                documents_searched=document_ids or [],
                processing_time_ms=processing_time,
                model_used="groq"
            )
        )


text_rag_service = TextRAGService()


async def get_text_rag_service() -> TextRAGService:
    return text_rag_service
