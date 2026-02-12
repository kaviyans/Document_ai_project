from typing import Optional, List, Dict, Any

from langchain.chains import RetrievalQA
from langchain.prompts import PromptTemplate
from langchain_core.documents import Document

from app.core.constants import ConfidenceLevel
from app.core.logging import get_logger
from app.services.llm.groq_client import groq_client
from app.services.embeddings.vector_store import vector_store_service
from app.services.llm.prompts import RAG_SYSTEM_PROMPT

logger = get_logger(__name__)


class RAGAgent:
    
    def __init__(self):
        self._qa_chain = None
    
    async def query(
        self,
        query: str,
        document_ids: Optional[List[str]] = None,
        top_k: int = 5,
        include_sources: bool = True
    ) -> Dict[str, Any]:
        try:
            search_results = await vector_store_service.search(
                query=query,
                document_ids=document_ids,
                top_k=top_k
            )
            
            if not search_results:
                return self._no_results_response()
            
            context_parts = []
            sources = []
            
            for doc, score in search_results:
                context_parts.append(doc.page_content)
                if include_sources:
                    sources.append({
                        "content": doc.page_content[:200],
                        "metadata": doc.metadata,
                        "score": float(score)
                    })
            
            context = "\n\n---\n\n".join(context_parts)
            
            answer = await self._generate_answer(query, context)
            
            confidence = self._assess_confidence(answer, search_results)
            
            verification = self._verify_answer(answer, context)
            
            return {
                "success": True,
                "answer": answer,
                "confidence": confidence,
                "sources": sources if include_sources else [],
                "verification": verification
            }
            
        except Exception as e:
            logger.error(f"RAG query failed: {str(e)}")
            return {
                "success": False,
                "answer": f"Query failed: {str(e)}",
                "confidence": ConfidenceLevel.LOW.value
            }
    
    async def _generate_answer(self, query: str, context: str) -> str:
        
        prompt = f"""Based on the following context, answer the user's question.
        
CONTEXT:
{context}

USER QUESTION: {query}

INSTRUCTIONS:
- Answer based ONLY on the provided context
- If the answer is not in the context, say so clearly
- Be concise and accurate
- Cite specific parts of the context when relevant

ANSWER:"""

        response = await groq_client.generate(
            prompt=prompt,
            system_prompt=RAG_SYSTEM_PROMPT,
            temperature=0.1
        )
        
        return response
    
    def _assess_confidence(
        self,
        answer: str,
        search_results: List[tuple]
    ) -> str:
        
        if not search_results:
            return ConfidenceLevel.LOW.value
        
        scores = [score for _, score in search_results]
        avg_score = sum(scores) / len(scores)
        
        if avg_score < 0.5:
            base_confidence = ConfidenceLevel.HIGH
        elif avg_score < 0.8:
            base_confidence = ConfidenceLevel.MEDIUM
        else:
            base_confidence = ConfidenceLevel.LOW
        
        uncertainty_indicators = [
            "not sure", "might", "possibly", "unclear",
            "not found", "cannot determine", "insufficient"
        ]
        
        answer_lower = answer.lower()
        for indicator in uncertainty_indicators:
            if indicator in answer_lower:
                return ConfidenceLevel.LOW.value
        
        return base_confidence.value
    
    def _verify_answer(self, answer: str, context: str) -> Dict[str, Any]:
        
        verification = {
            "grounded": True,
            "warnings": []
        }
        
        answer_sentences = answer.split('.')
        context_lower = context.lower()
        
        ungrounded_count = 0
        for sentence in answer_sentences:
            sentence = sentence.strip()
            if len(sentence) < 10:
                continue
            words = sentence.lower().split()
            key_words = [w for w in words if len(w) > 4]
            
            if key_words:
                found = sum(1 for w in key_words if w in context_lower)
                if found < len(key_words) * 0.3:
                    ungrounded_count += 1
        
        if ungrounded_count > len(answer_sentences) * 0.3:
            verification["grounded"] = False
            verification["warnings"].append(
                "Answer may contain information not found in context"
            )
        
        return verification
    
    def _no_results_response(self) -> Dict[str, Any]:
        return {
            "success": True,
            "answer": "I could not find relevant information in the uploaded documents to answer your question. Please ensure the relevant document has been uploaded and try rephrasing your question.",
            "confidence": ConfidenceLevel.LOW.value,
            "sources": [],
            "verification": {"grounded": True, "warnings": []}
        }


class MultiDocumentRAGAgent(RAGAgent):
    
    async def query_with_comparison(
        self,
        query: str,
        document_ids: List[str],
        comparison_mode: bool = False
    ) -> Dict[str, Any]:
        if comparison_mode and len(document_ids) > 1:
            doc_results = {}
            for doc_id in document_ids:
                result = await self.query(
                    query=query,
                    document_ids=[doc_id],
                    top_k=3
                )
                doc_results[doc_id] = result
            
            return await self._synthesize_comparison(query, doc_results)
        else:
            return await self.query(
                query=query,
                document_ids=document_ids
            )
    
    async def _synthesize_comparison(
        self,
        query: str,
        doc_results: Dict[str, Dict]
    ) -> Dict[str, Any]:
        
        comparison_parts = []
        for doc_id, result in doc_results.items():
            comparison_parts.append(f"Document {doc_id}:\n{result['answer']}")
        
        comparison_context = "\n\n---\n\n".join(comparison_parts)
        
        synthesis_prompt = f"""Compare the following information from different documents regarding the user's question.

USER QUESTION: {query}

DOCUMENT ANSWERS:
{comparison_context}

Provide a synthesis that:
1. Highlights similarities
2. Notes any differences or contradictions
3. Indicates which document each piece of information comes from

SYNTHESIS:"""

        synthesis = await groq_client.generate(
            prompt=synthesis_prompt,
            temperature=0.2
        )
        
        return {
            "success": True,
            "answer": synthesis,
            "confidence": ConfidenceLevel.MEDIUM.value,
            "individual_results": doc_results,
            "comparison_mode": True
        }


rag_agent = RAGAgent()
multi_doc_rag_agent = MultiDocumentRAGAgent()


async def get_rag_agent() -> RAGAgent:
    return rag_agent


async def get_multi_doc_rag_agent() -> MultiDocumentRAGAgent:
    return multi_doc_rag_agent
