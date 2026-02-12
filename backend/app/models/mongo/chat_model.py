from datetime import datetime
from typing import Optional, List, Dict, Any, Annotated
from pydantic import BaseModel, Field, BeforeValidator
from bson import ObjectId

from app.core.constants import QueryIntent, ConfidenceLevel


def validate_object_id(v: Any) -> ObjectId:
    if isinstance(v, ObjectId):
        return v
    if isinstance(v, str) and ObjectId.is_valid(v):
        return ObjectId(v)
    raise ValueError("Invalid ObjectId")


PyObjectId = Annotated[ObjectId, BeforeValidator(validate_object_id)]


class QueryResponse(BaseModel):
    
    answer: str
    confidence: ConfidenceLevel
    source: str
    source_documents: Optional[List[str]] = None
    rows_used: Optional[List[int]] = None
    columns_used: Optional[List[str]] = None
    reasoning_steps: Optional[List[str]] = None


class ChatMessage(BaseModel):
    
    role: str
    content: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    
    query_intent: Optional[QueryIntent] = None
    response_data: Optional[QueryResponse] = None
    
    processing_time_ms: Optional[int] = None
    tokens_used: Optional[int] = None


class ChatSession(BaseModel):
    
    id: Optional[PyObjectId] = Field(alias="_id", default=None)
    
    session_id: str
    document_ids: List[str] = Field(default_factory=list)
    
    messages: List[ChatMessage] = Field(default_factory=list)
    
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    
    total_queries: int = 0
    successful_queries: int = 0
    
    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {
            ObjectId: str,
            datetime: lambda v: v.isoformat()
        }
    
    def add_message(self, message: ChatMessage) -> None:
        self.messages.append(message)
        self.updated_at = datetime.utcnow()
        if message.role == "user":
            self.total_queries += 1
        elif message.role == "assistant" and message.response_data:
            if message.response_data.confidence in [ConfidenceLevel.HIGH, ConfidenceLevel.MEDIUM]:
                self.successful_queries += 1
    
    def to_dict(self) -> Dict[str, Any]:
        data = self.model_dump(by_alias=True, exclude_none=True)
        if data.get("_id"):
            data["_id"] = ObjectId(data["_id"])
        return data
