from typing import Dict, Any, List, Optional
import re

from app.core.constants import ConfidenceLevel
from app.core.logging import get_logger
from app.services.llm.groq_client import groq_client

logger = get_logger(__name__)


class SafetyAgent:
    
    UNCERTAINTY_PHRASES = [
        "i think", "probably", "might be", "possibly",
        "it seems", "appears to be", "could be", "may be",
        "not entirely sure", "to my knowledge", "as far as i know"
    ]
    
    FABRICATION_INDICATORS = [
        "based on my training", "generally speaking",
        "typically", "in most cases", "usually",
        "common practice", "it's known that"
    ]
    
    MISSING_DATA_PHRASES = [
        "not found", "not available", "cannot find",
        "not present", "no information", "insufficient data",
        "not mentioned", "not specified"
    ]
    
    async def validate_response(
        self,
        answer: str,
        context: str,
        query: str
    ) -> Dict[str, Any]:
        validation = {
            "valid": True,
            "confidence": ConfidenceLevel.HIGH.value,
            "warnings": [],
            "suggestions": []
        }
        
        answer_lower = answer.lower()
        context_lower = context.lower()
        
        uncertainty_count = sum(
            1 for phrase in self.UNCERTAINTY_PHRASES
            if phrase in answer_lower
        )
        
        if uncertainty_count > 0:
            validation["warnings"].append(
                f"Response contains {uncertainty_count} uncertainty indicator(s)"
            )
            if uncertainty_count >= 2:
                validation["confidence"] = ConfidenceLevel.MEDIUM.value
        
        fabrication_count = sum(
            1 for phrase in self.FABRICATION_INDICATORS
            if phrase in answer_lower
        )
        
        if fabrication_count > 0:
            validation["warnings"].append(
                "Response may contain information not from documents"
            )
            validation["confidence"] = ConfidenceLevel.LOW.value
            validation["suggestions"].append(
                "Consider regenerating with stricter context adherence"
            )
        
        grounding_score = self._check_grounding(answer, context)
        
        if grounding_score < 0.3:
            validation["valid"] = False
            validation["warnings"].append(
                "Answer appears to contain information not found in context"
            )
            validation["confidence"] = ConfidenceLevel.LOW.value
        elif grounding_score < 0.6:
            validation["confidence"] = ConfidenceLevel.MEDIUM.value
            validation["warnings"].append(
                "Answer may contain some inferred information"
            )
        
        is_honest_missing = any(
            phrase in answer_lower
            for phrase in self.MISSING_DATA_PHRASES
        )
        
        if is_honest_missing:
            validation["warnings"] = []
            validation["confidence"] = ConfidenceLevel.HIGH.value
            validation["valid"] = True
        
        return validation
    
    def _check_grounding(self, answer: str, context: str) -> float:
        common_words = {
            'the', 'a', 'an', 'is', 'are', 'was', 'were', 'be', 'been',
            'being', 'have', 'has', 'had', 'do', 'does', 'did', 'will',
            'would', 'could', 'should', 'may', 'might', 'can', 'must',
            'shall', 'to', 'of', 'in', 'for', 'on', 'with', 'at', 'by',
            'from', 'as', 'into', 'through', 'during', 'before', 'after',
            'above', 'below', 'between', 'under', 'again', 'further',
            'then', 'once', 'here', 'there', 'when', 'where', 'why',
            'how', 'all', 'each', 'few', 'more', 'most', 'other', 'some',
            'such', 'no', 'nor', 'not', 'only', 'own', 'same', 'so',
            'than', 'too', 'very', 'just', 'and', 'but', 'if', 'or',
            'because', 'until', 'while', 'this', 'that', 'these', 'those',
            'it', 'its'
        }
        
        answer_words = set(
            word.lower() for word in re.findall(r'\b\w+\b', answer)
            if len(word) > 2 and word.lower() not in common_words
        )
        
        context_lower = context.lower()
        
        if not answer_words:
            return 1.0
        
        grounded_count = sum(
            1 for word in answer_words
            if word in context_lower
        )
        
        return grounded_count / len(answer_words)
    
    async def assess_confidence(
        self,
        answer: str,
        context: str,
        retrieval_scores: Optional[List[float]] = None
    ) -> ConfidenceLevel:
        grounding = self._check_grounding(answer, context)
        
        retrieval_confidence = 1.0
        if retrieval_scores:
            avg_score = sum(retrieval_scores) / len(retrieval_scores)
            if avg_score < 0.5:
                retrieval_confidence = 1.0
            elif avg_score < 0.8:
                retrieval_confidence = 0.7
            else:
                retrieval_confidence = 0.4
        
        answer_lower = answer.lower()
        uncertainty_penalty = sum(
            0.1 for phrase in self.UNCERTAINTY_PHRASES
            if phrase in answer_lower
        )
        
        overall = (grounding * 0.4 + retrieval_confidence * 0.4 + (1 - uncertainty_penalty) * 0.2)
        
        if overall >= 0.7:
            return ConfidenceLevel.HIGH
        elif overall >= 0.4:
            return ConfidenceLevel.MEDIUM
        else:
            return ConfidenceLevel.LOW
    
    def sanitize_output(self, text: str) -> str:
        text = re.sub(r'<script[^>]*>.*?</script>', '', text, flags=re.IGNORECASE | re.DOTALL)
        text = re.sub(r'<[^>]+>', '', text)
        
        text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
        
        max_length = 10000
        if len(text) > max_length:
            text = text[:max_length] + "... [truncated]"
        
        return text.strip()
    
    async def check_for_hallucination(
        self,
        answer: str,
        context: str
    ) -> Dict[str, Any]:
        result = {
            "has_hallucination": False,
            "confidence": 0.0,
            "details": []
        }
        
        grounding_score = self._check_grounding(answer, context)
        
        if grounding_score < 0.3:
            result["has_hallucination"] = True
            result["confidence"] = 1 - grounding_score
            result["details"].append("Low grounding score indicates potential hallucination")
        
        answer_numbers = set(re.findall(r'\b\d+(?:\.\d+)?\b', answer))
        context_numbers = set(re.findall(r'\b\d+(?:\.\d+)?\b', context))
        
        fabricated_numbers = answer_numbers - context_numbers
        if fabricated_numbers:
            result["has_hallucination"] = True
            result["confidence"] = max(result["confidence"], 0.7)
            result["details"].append(f"Numbers not in context: {fabricated_numbers}")
        
        return result


safety_agent = SafetyAgent()


async def get_safety_agent() -> SafetyAgent:
    return safety_agent
