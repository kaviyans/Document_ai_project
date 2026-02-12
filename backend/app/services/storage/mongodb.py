from typing import Optional, List, Dict, Any
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from bson import ObjectId
from contextlib import asynccontextmanager

from app.core.config import settings
from app.core.logging import get_logger
from app.core.constants import DocumentStatus
from app.models.mongo.document_model import DocumentModel, ChunkModel
from app.models.mongo.chat_model import ChatSession, ChatMessage

logger = get_logger(__name__)


class MongoDBService:
    
    def __init__(self):
        self.client: Optional[AsyncIOMotorClient] = None
        self.db: Optional[AsyncIOMotorDatabase] = None
        self._connected = False
    
    async def connect(self) -> None:
        try:
            self.client = AsyncIOMotorClient(
                settings.MONGODB_URL,
                maxPoolSize=50,
                minPoolSize=10,
                serverSelectionTimeoutMS=5000
            )
            self.db = self.client[settings.MONGODB_DB_NAME]
            
            await self.client.admin.command('ping')
            self._connected = True
            
            await self._create_indexes()
            
            logger.info("Successfully connected to MongoDB")
        except Exception as e:
            logger.error(f"Failed to connect to MongoDB: {str(e)}")
            raise
    
    async def disconnect(self) -> None:
        if self.client:
            self.client.close()
            self._connected = False
            logger.info("Disconnected from MongoDB")
    
    async def _create_indexes(self) -> None:
        try:
            await self.db.documents.create_index("file_hash")
            await self.db.documents.create_index("status")
            await self.db.documents.create_index("created_at")
            await self.db.documents.create_index("file_type")
            
            await self.db.chunks.create_index([("document_id", 1), ("chunk_index", 1)])
            
            await self.db.chat_sessions.create_index("session_id", unique=True)
            await self.db.chat_sessions.create_index("document_ids")
            
            logger.info("MongoDB indexes created successfully")
        except Exception as e:
            logger.warning(f"Index creation warning: {str(e)}")
    
    @property
    def is_connected(self) -> bool:
        return self._connected
    
    async def create_document(self, document: DocumentModel) -> str:
        doc_dict = document.to_dict()
        if "_id" in doc_dict and doc_dict["_id"] is None:
            del doc_dict["_id"]
        
        result = await self.db.documents.insert_one(doc_dict)
        logger.info(f"Created document with ID: {result.inserted_id}")
        return str(result.inserted_id)
    
    async def get_document(self, document_id: str) -> Optional[DocumentModel]:
        try:
            doc = await self.db.documents.find_one({"_id": ObjectId(document_id)})
            if doc:
                return DocumentModel.from_dict(doc)
            return None
        except Exception as e:
            logger.error(f"Error getting document {document_id}: {str(e)}")
            return None
    
    async def get_document_by_hash(self, file_hash: str) -> Optional[DocumentModel]:
        doc = await self.db.documents.find_one({"file_hash": file_hash})
        if doc:
            return DocumentModel.from_dict(doc)
        return None
    
    async def get_all_documents(
        self,
        status: Optional[DocumentStatus] = None,
        skip: int = 0,
        limit: int = 100
    ) -> List[DocumentModel]:
        query = {}
        if status:
            query["status"] = status.value
        
        cursor = self.db.documents.find(query).sort("created_at", -1).skip(skip).limit(limit)
        documents = await cursor.to_list(length=limit)
        return [DocumentModel.from_dict(doc) for doc in documents]
    
    async def update_document(
        self,
        document_id: str,
        updates: Dict[str, Any]
    ) -> bool:
        updates["updated_at"] = datetime.utcnow()
        result = await self.db.documents.update_one(
            {"_id": ObjectId(document_id)},
            {"$set": updates}
        )
        return result.modified_count > 0
    
    async def update_document_status(
        self,
        document_id: str,
        status: DocumentStatus,
        error_message: Optional[str] = None
    ) -> bool:
        updates = {
            "status": status.value,
            "updated_at": datetime.utcnow()
        }
        if status == DocumentStatus.COMPLETED:
            updates["processed_at"] = datetime.utcnow()
        if error_message:
            updates["error_message"] = error_message
        
        return await self.update_document(document_id, updates)
    
    async def delete_document(self, document_id: str) -> bool:
        try:
            await self.db.chunks.delete_many({"document_id": document_id})
            
            result = await self.db.documents.delete_one({"_id": ObjectId(document_id)})
            
            if result.deleted_count > 0:
                logger.info(f"Deleted document {document_id}")
                return True
            return False
        except Exception as e:
            logger.error(f"Error deleting document {document_id}: {str(e)}")
            return False
    
    async def count_documents(self, status: Optional[DocumentStatus] = None) -> int:
        query = {}
        if status:
            query["status"] = status.value
        return await self.db.documents.count_documents(query)
    
    async def save_chunks(self, chunks: List[ChunkModel]) -> List[str]:
        chunk_dicts = []
        for chunk in chunks:
            chunk_dict = chunk.model_dump(by_alias=True, exclude_none=True)
            if "_id" in chunk_dict and chunk_dict["_id"] is None:
                del chunk_dict["_id"]
            chunk_dicts.append(chunk_dict)
        
        result = await self.db.chunks.insert_many(chunk_dicts)
        return [str(id) for id in result.inserted_ids]
    
    async def get_chunks_by_document(self, document_id: str) -> List[ChunkModel]:
        cursor = self.db.chunks.find({"document_id": document_id}).sort("chunk_index", 1)
        chunks = await cursor.to_list(length=None)
        return [ChunkModel(**chunk) for chunk in chunks]
    
    async def create_chat_session(self, session: ChatSession) -> str:
        session_dict = session.to_dict()
        if "_id" in session_dict and session_dict["_id"] is None:
            del session_dict["_id"]
        
        result = await self.db.chat_sessions.insert_one(session_dict)
        return str(result.inserted_id)
    
    async def get_chat_session(self, session_id: str) -> Optional[ChatSession]:
        session = await self.db.chat_sessions.find_one({"session_id": session_id})
        if session:
            return ChatSession(**session)
        return None
    
    async def add_message_to_session(
        self,
        session_id: str,
        message: ChatMessage
    ) -> bool:
        result = await self.db.chat_sessions.update_one(
            {"session_id": session_id},
            {
                "$push": {"messages": message.model_dump()},
                "$set": {"updated_at": datetime.utcnow()},
                "$inc": {
                    "total_queries": 1 if message.role == "user" else 0
                }
            }
        )
        return result.modified_count > 0


mongodb_service = MongoDBService()


async def get_db() -> MongoDBService:
    return mongodb_service
