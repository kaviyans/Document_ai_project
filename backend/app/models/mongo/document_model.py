from datetime import datetime
from typing import Optional, List, Dict, Any, Annotated
from pydantic import BaseModel, Field, BeforeValidator
from bson import ObjectId

from app.core.constants import FileType, DocumentStatus


def validate_object_id(v: Any) -> ObjectId:
    if isinstance(v, ObjectId):
        return v
    if isinstance(v, str) and ObjectId.is_valid(v):
        return ObjectId(v)
    raise ValueError("Invalid ObjectId")


PyObjectId = Annotated[ObjectId, BeforeValidator(validate_object_id)]


class DocumentMetadata(BaseModel):
    
    page_count: Optional[int] = None
    word_count: Optional[int] = None
    row_count: Optional[int] = None
    column_count: Optional[int] = None
    column_names: Optional[List[str]] = None
    data_types: Optional[Dict[str, str]] = None
    sheet_names: Optional[List[str]] = None
    author: Optional[str] = None
    title: Optional[str] = None
    subject: Optional[str] = None
    
    class Config:
        extra = "allow"


class DocumentModel(BaseModel):
    
    id: Optional[PyObjectId] = Field(alias="_id", default=None)
    
    filename: str
    original_filename: str
    file_type: FileType
    file_size: int
    file_hash: str
    mime_type: str
    
    storage_path: str
    vector_store_id: Optional[str] = None
    
    status: DocumentStatus = DocumentStatus.PENDING
    error_message: Optional[str] = None
    
    metadata: DocumentMetadata = Field(default_factory=DocumentMetadata)
    
    is_structured: bool = False
    dataframe_path: Optional[str] = None
    
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
    processed_at: Optional[datetime] = None
    
    chunk_count: Optional[int] = None
    
    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {
            ObjectId: str,
            datetime: lambda v: v.isoformat()
        }
    
    def to_dict(self) -> Dict[str, Any]:
        data = self.model_dump(by_alias=True, exclude_none=True)
        if data.get("_id"):
            data["_id"] = ObjectId(data["_id"])
        return data
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DocumentModel":
        if "_id" in data:
            data["_id"] = str(data["_id"])
        return cls(**data)


class ChunkModel(BaseModel):
    
    id: Optional[PyObjectId] = Field(alias="_id", default=None)
    document_id: str
    chunk_index: int
    content: str
    
    page_number: Optional[int] = None
    section: Optional[str] = None
    
    embedding_id: Optional[str] = None
    
    metadata: Dict[str, Any] = Field(default_factory=dict)
    
    created_at: datetime = Field(default_factory=datetime.utcnow)
    
    class Config:
        populate_by_name = True
        arbitrary_types_allowed = True
        json_encoders = {ObjectId: str}
