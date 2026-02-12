from typing import Optional, List
from pydantic import BaseModel, Field, field_validator

from app.core.constants import QueryIntent


class QueryRequest(BaseModel):
    
    query: str = Field(..., min_length=1, max_length=2000)
    document_ids: Optional[List[str]] = None
    session_id: Optional[str] = None
    
    force_intent: Optional[QueryIntent] = None
    include_reasoning: bool = False
    max_results: int = Field(default=5, ge=1, le=20)
    
    @field_validator('query')
    @classmethod
    def validate_query(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Query cannot be empty")
        return v
    
    class Config:
        json_schema_extra = {
            "example": {
                "query": "What is the total revenue for Q4 2025?",
                "document_ids": ["507f1f77bcf86cd799439011"],
                "session_id": "session_abc123",
                "include_reasoning": True
            }
        }


class QueryMetadata(BaseModel):
    
    intent: QueryIntent
    documents_searched: List[str]
    processing_time_ms: int
    tokens_used: Optional[int] = None
    model_used: str


class SourceReference(BaseModel):
    
    document_id: str
    document_name: str
    source_type: str
    
    page_number: Optional[int] = None
    section: Optional[str] = None
    excerpt: Optional[str] = None
    
    rows_used: Optional[List[int]] = None
    columns_used: Optional[List[str]] = None


class QueryResponse(BaseModel):
    
    success: bool
    answer: str
    confidence: str
    source: str
    
    sources: List[SourceReference] = Field(default_factory=list)
    reasoning_steps: Optional[List[str]] = None
    
    table_preview: Optional[List[dict]] = None
    rows_used: Optional[List[int]] = None
    columns_used: Optional[List[str]] = None
    
    metadata: Optional[QueryMetadata] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "success": True,
                "answer": "The total revenue for Q4 2025 is $1,234,567.89",
                "confidence": "high",
                "source": "excel",
                "sources": [
                    {
                        "document_id": "507f1f77bcf86cd799439011",
                        "document_name": "sales_data.xlsx",
                        "source_type": "xlsx",
                        "rows_used": [1, 2, 3, 4, 5],
                        "columns_used": ["Date", "Revenue"]
                    }
                ],
                "reasoning_steps": [
                    "Identified query as revenue calculation",
                    "Filtered data for Q4 2025 (October-December)",
                    "Summed Revenue column for filtered rows",
                    "Result: $1,234,567.89"
                ],
                "rows_used": [1, 2, 3, 4, 5],
                "columns_used": ["Date", "Revenue"]
            }
        }


class IntentClassification(BaseModel):
    
    intent: QueryIntent
    confidence: float
    reasoning: str
    
    class Config:
        json_schema_extra = {
            "example": {
                "intent": "excel_query",
                "confidence": 0.95,
                "reasoning": "Query contains 'total revenue' which indicates numerical aggregation on structured data"
            }
        }
