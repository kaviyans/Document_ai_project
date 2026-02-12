from typing import List, Dict, Any, Optional
from datetime import datetime

from app.core.constants import ConfidenceLevel, QueryIntent
from app.core.logging import get_logger
from app.services.query.text_rag_service import text_rag_service
from app.services.query.excel_query_service import excel_query_service
from app.services.storage.mongodb import mongodb_service
from app.services.llm.groq_client import groq_client
from app.models.schemas.query_schema import QueryResponse, SourceReference, QueryMetadata

logger = get_logger(__name__)


class MixedQueryService:
    
    async def query(
        self,
        query: str,
        document_ids: List[str],
        include_reasoning: bool = False
    ) -> QueryResponse:
        start_time = datetime.utcnow()
        
        try:
            text_doc_ids = []
            structured_doc_ids = []
            
            for doc_id in document_ids:
                doc = await mongodb_service.get_document(doc_id)
                if doc:
                    if doc.is_structured:
                        structured_doc_ids.append(doc_id)
                    else:
                        text_doc_ids.append(doc_id)
            
            text_result = None
            excel_result = None
            
            if text_doc_ids:
                text_result = await text_rag_service.query(
                    query=query,
                    document_ids=text_doc_ids,
                    include_reasoning=include_reasoning
                )
            
            if structured_doc_ids:
                excel_result = await excel_query_service.query(
                    query=query,
                    document_ids=structured_doc_ids,
                    include_reasoning=include_reasoning
                )
            
            combined_result = await self._combine_results(
                query=query,
                text_result=text_result,
                excel_result=excel_result,
                include_reasoning=include_reasoning
            )
            
            processing_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)
            
            sources = []
            if text_result and text_result.sources:
                sources.extend(text_result.sources)
            if excel_result and excel_result.sources:
                sources.extend(excel_result.sources)
            
            return QueryResponse(
                success=True,
                answer=combined_result["answer"],
                confidence=combined_result["confidence"],
                source="mixed",
                sources=sources,
                reasoning_steps=combined_result.get("reasoning_steps"),
                table_preview=excel_result.table_preview if excel_result else None,
                metadata=QueryMetadata(
                    intent="mixed_query",
                    documents_searched=document_ids,
                    processing_time_ms=processing_time,
                    model_used="groq + pandas"
                )
            )
            
        except Exception as e:
            logger.error(f"Mixed query failed: {str(e)}")
            return QueryResponse(
                success=False,
                answer=f"Query processing failed: {str(e)}",
                confidence=ConfidenceLevel.LOW.value,
                source="error"
            )
    
    async def _combine_results(
        self,
        query: str,
        text_result: Optional[QueryResponse],
        excel_result: Optional[QueryResponse],
        include_reasoning: bool
    ) -> Dict[str, Any]:
        
        if not text_result and excel_result:
            return {
                "answer": excel_result.answer,
                "confidence": excel_result.confidence,
                "reasoning_steps": excel_result.reasoning_steps
            }
        
        if not excel_result and text_result:
            return {
                "answer": text_result.answer,
                "confidence": text_result.confidence,
                "reasoning_steps": text_result.reasoning_steps
            }
        
        if text_result and excel_result:
            combination_prompt = f"""Based on the user's question and the information from different sources, provide a comprehensive answer.

User Question: {query}

Information from Text Documents:
{text_result.answer}

Information from Structured Data (Excel/CSV):
{excel_result.answer}

INSTRUCTIONS:
1. Synthesize information from both sources
2. Clearly indicate which information comes from which source
3. If sources conflict, note the discrepancy
4. Be concise but complete
5. Do not add information beyond what was provided

Combined Answer:"""

            try:
                combined_answer = await groq_client.generate(
                    prompt=combination_prompt,
                    temperature=0.2
                )
                
                text_conf = self._confidence_to_num(text_result.confidence)
                excel_conf = self._confidence_to_num(excel_result.confidence)
                avg_conf = (text_conf + excel_conf) / 2
                
                if avg_conf >= 0.7:
                    confidence = ConfidenceLevel.HIGH.value
                elif avg_conf >= 0.4:
                    confidence = ConfidenceLevel.MEDIUM.value
                else:
                    confidence = ConfidenceLevel.LOW.value
                
                reasoning_steps = []
                if include_reasoning:
                    reasoning_steps = [
                        "Retrieved context from text documents",
                        f"Text query confidence: {text_result.confidence}",
                        "Executed query on structured data",
                        f"Excel query confidence: {excel_result.confidence}",
                        "Combined results from both sources"
                    ]
                    if text_result.reasoning_steps:
                        reasoning_steps.extend([f"Text: {s}" for s in text_result.reasoning_steps[:3]])
                    if excel_result.reasoning_steps:
                        reasoning_steps.extend([f"Excel: {s}" for s in excel_result.reasoning_steps[:3]])
                
                return {
                    "answer": combined_answer,
                    "confidence": confidence,
                    "reasoning_steps": reasoning_steps
                }
                
            except Exception as e:
                logger.warning(f"Failed to combine results with LLM: {str(e)}")
                return {
                    "answer": f"From text documents: {text_result.answer}\n\nFrom data files: {excel_result.answer}",
                    "confidence": ConfidenceLevel.MEDIUM.value,
                    "reasoning_steps": ["Combined results without LLM synthesis"]
                }
        
        return {
            "answer": "The requested information is not present in the uploaded documents.",
            "confidence": ConfidenceLevel.LOW.value,
            "reasoning_steps": ["No data found in either text or structured documents"]
        }
    
    def _confidence_to_num(self, confidence: str) -> float:
        mapping = {
            "high": 0.9,
            "medium": 0.6,
            "low": 0.3
        }
        return mapping.get(confidence.lower(), 0.5)


class MetadataQueryService:
    
    async def query(
        self,
        query: str,
        document_ids: Optional[List[str]] = None
    ) -> QueryResponse:
        start_time = datetime.utcnow()
        
        try:

            if not documents:
                return QueryResponse(
                    success=True,
                    answer="No documents found.",
                    confidence=ConfidenceLevel.HIGH.value,
                    source="metadata"
                )
            
            metadata_info = self._build_metadata_summary(documents)
            
            prompt = f"""Based on the following document metadata, answer the user's question.

Document Information:
{metadata_info}

User Question: {query}

Provide a clear, factual answer based only on the metadata provided."""

            answer = await groq_client.generate(prompt=prompt, temperature=0.1)
            
            processing_time = int((datetime.utcnow() - start_time).total_seconds() * 1000)
            
            return QueryResponse(
                success=True,
                answer=answer,
                confidence=ConfidenceLevel.HIGH.value,
                source="metadata",
                metadata=QueryMetadata(
                    intent="metadata_query",
                    documents_searched=[str(d.id) for d in documents],
                    processing_time_ms=processing_time,
                    model_used="groq"
                )
            )
            
        except Exception as e:
            logger.error(f"Metadata query failed: {str(e)}")
            return QueryResponse(
                success=False,
                answer=f"Query failed: {str(e)}",
                confidence=ConfidenceLevel.LOW.value,
                source="error"
            )
    
    def _build_metadata_summary(self, documents) -> str:
        summaries = []
        
        for doc in documents:
            summary = f"""
Document: {doc.filename}
- Original name: {doc.original_filename}
- Type: {doc.file_type.value}
- Size: {doc.file_size:,} bytes ({doc.file_size / 1024:.1f} KB)
- Status: {doc.status.value}
- Uploaded: {doc.created_at.strftime('%Y-%m-%d %H:%M:%S')}"""
            
            if doc.metadata:
                if doc.metadata.page_count:
                    summary += f"\n- Pages: {doc.metadata.page_count}"
                if doc.metadata.word_count:
                    summary += f"\n- Word count: {doc.metadata.word_count:,}"
                if doc.metadata.row_count:
                    summary += f"\n- Rows: {doc.metadata.row_count:,}"
                if doc.metadata.column_count:
                    summary += f"\n- Columns: {doc.metadata.column_count}"
                if doc.metadata.column_names:
                    summary += f"\n- Column names: {', '.join(doc.metadata.column_names[:10])}"
            
            summaries.append(summary)
        
        return "\n\n".join(summaries)


mixed_query_service = MixedQueryService()
metadata_query_service = MetadataQueryService()


async def get_mixed_query_service() -> MixedQueryService:
    return mixed_query_service


async def get_metadata_query_service() -> MetadataQueryService:
    return metadata_query_service
