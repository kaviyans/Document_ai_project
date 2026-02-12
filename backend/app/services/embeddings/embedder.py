import asyncio
from typing import List, Optional
from functools import lru_cache
import numpy as np

from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class EmbeddingService:
    
    def __init__(self):
        self._embeddings: Optional[HuggingFaceEmbeddings] = None
        self._text_splitter: Optional[RecursiveCharacterTextSplitter] = None
        self._initialized = False
    
    async def initialize(self) -> None:
        if self._initialized:
            return
        
        try:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, self._load_model)
            self._initialized = True
            logger.info(f"Embedding model initialized: {settings.EMBEDDING_MODEL}")
        except Exception as e:
            logger.error(f"Failed to initialize embedding model: {str(e)}")
            raise
    
    def _load_model(self) -> None:
        self._embeddings = HuggingFaceEmbeddings(
            model_name=settings.EMBEDDING_MODEL,
            model_kwargs={'device': 'cpu'},
            encode_kwargs={'normalize_embeddings': True}
        )
        
        self._text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.CHUNK_SIZE,
            chunk_overlap=settings.CHUNK_OVERLAP,
            length_function=len,
            separators=["\n\n", "\n", ". ", " ", ""]
        )
    
    @property
    def embeddings(self) -> HuggingFaceEmbeddings:
        if not self._embeddings:
            raise RuntimeError("Embedding service not initialized")
        return self._embeddings
    
    @property
    def text_splitter(self) -> RecursiveCharacterTextSplitter:
        if not self._text_splitter:
            raise RuntimeError("Embedding service not initialized")
        return self._text_splitter
    
    async def embed_text(self, text: str) -> List[float]:
        if not self._initialized:
            await self.initialize()
        
        loop = asyncio.get_event_loop()
        embedding = await loop.run_in_executor(
            None,
            self._embeddings.embed_query,
            text
        )
        return embedding
    
    async def embed_texts(self, texts: List[str]) -> List[List[float]]:
        if not self._initialized:
            await self.initialize()
        
        loop = asyncio.get_event_loop()
        embeddings = await loop.run_in_executor(
            None,
            self._embeddings.embed_documents,
            texts
        )
        return embeddings
    
    def split_text(self, text: str) -> List[str]:
        if not self._text_splitter:
            raise RuntimeError("Embedding service not initialized")
        
        return self._text_splitter.split_text(text)
    
    def split_documents(self, texts: List[str], metadatas: List[dict] = None):
        from langchain_core.documents import Document
        
        if metadatas is None:
            metadatas = [{}] * len(texts)
        
        documents = []
        for text, metadata in zip(texts, metadatas):
            chunks = self.split_text(text)
            for i, chunk in enumerate(chunks):
                chunk_metadata = {**metadata, "chunk_index": i}
                documents.append(Document(page_content=chunk, metadata=chunk_metadata))
        
        return documents
    
    def get_embedding_dimension(self) -> int:
        """Get the dimension of the embedding vectors."""
        if not self._embeddings:
            return 384  # Default for all-MiniLM-L6-v2
        
        # Get dimension by embedding a test string
        test_embedding = self._embeddings.embed_query("test")
        return len(test_embedding)


embedding_service = EmbeddingService()


async def get_embedding_service() -> EmbeddingService:
    """Get embedding service instance."""
    if not embedding_service._initialized:
        await embedding_service.initialize()
    return embedding_service
