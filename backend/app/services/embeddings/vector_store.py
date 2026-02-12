import asyncio
import os
import json
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path

from langchain_community.vectorstores import FAISS, Chroma
from langchain_core.documents import Document

from app.core.config import settings
from app.core.logging import get_logger
from app.services.embeddings.embedder import embedding_service

logger = get_logger(__name__)


class VectorStoreService:
    
    def __init__(self):
        self._store = None
        self._store_type = settings.VECTOR_STORE_TYPE
        self._store_path = Path(settings.VECTOR_STORE_PATH)
        self._metadata_path = self._store_path / "metadata.json"
        self._document_stores: Dict[str, Any] = {}
        self._initialized = False
        
        self._store_path.mkdir(parents=True, exist_ok=True)
    
    async def initialize(self) -> None:
        if self._initialized:
            return
        
        try:
            if not embedding_service._initialized:
                await embedding_service.initialize()
            
            self._load_metadata()
            
            await self._load_existing_stores()
            
            self._initialized = True
            logger.info(f"Vector store initialized: {self._store_type}")
            
        except Exception as e:
            logger.error(f"Failed to initialize vector store: {str(e)}")
            raise
    
    def _load_metadata(self) -> None:
        if self._metadata_path.exists():
            with open(self._metadata_path, 'r') as f:
                self._metadata = json.load(f)
        else:
            self._metadata = {"documents": {}}
    
    def _save_metadata(self) -> None:
        with open(self._metadata_path, 'w') as f:
            json.dump(self._metadata, f, indent=2)
    
    async def _load_existing_stores(self) -> None:
        logger.info(f"Loading existing stores from metadata: {self._metadata.get('documents', {}).keys()}")
        for doc_id, doc_meta in self._metadata.get("documents", {}).items():
            store_path = self._store_path / doc_id
            logger.info(f"Checking store path: {store_path}, exists: {store_path.exists()}")
            if store_path.exists():
                try:
                    store = await self._load_store(str(store_path))
                    if store:
                        self._document_stores[doc_id] = store
                        logger.info(f"Loaded vector store for document: {doc_id}")
                    else:
                        logger.warning(f"Store loaded but was None for {doc_id}")
                except Exception as e:
                    logger.error(f"Failed to load store for {doc_id}: {str(e)}", exc_info=True)
    
    async def _load_store(self, path: str):
        loop = asyncio.get_event_loop()
        
        if self._store_type == "faiss":
            return await loop.run_in_executor(
                None,
                lambda: FAISS.load_local(
                    path,
                    embedding_service.embeddings,
                    allow_dangerous_deserialization=True
                )
            )
        else:  # Chroma
            return Chroma(
                persist_directory=path,
                embedding_function=embedding_service.embeddings
            )
    
    async def add_documents(
        self,
        document_id: str,
        documents: List[Document]
    ) -> str:
        if not self._initialized:
            await self.initialize()
        
        try:
            loop = asyncio.get_event_loop()
            store_path = self._store_path / document_id
            
            if self._store_type == "faiss":
                store = await loop.run_in_executor(
                    None,
                    lambda: FAISS.from_documents(
                        documents,
                        embedding_service.embeddings
                    )
                )
                
                await loop.run_in_executor(
                    None,
                    lambda: store.save_local(str(store_path))
                )
                
            else:  # Chroma
                store = Chroma.from_documents(
                    documents,
                    embedding_service.embeddings,
                    persist_directory=str(store_path)
                )
            
            self._document_stores[document_id] = store
            
            self._metadata["documents"][document_id] = {
                "chunk_count": len(documents),
                "store_path": str(store_path),
                "store_type": self._store_type
            }
            self._save_metadata()
            
            logger.info(f"Added {len(documents)} chunks to vector store for document: {document_id}")
            return document_id
            
        except Exception as e:
            logger.error(f"Failed to add documents to vector store: {str(e)}")
            raise
    
    async def search(
        self,
        query: str,
        document_ids: Optional[List[str]] = None,
        top_k: int = None
    ) -> List[Tuple[Document, float]]:
        if not self._initialized:
            await self.initialize()
        
        top_k = top_k or settings.TOP_K_RESULTS
        
        try:
            results = []
            
            if document_ids:
                stores_to_search = [
                    (doc_id, self._document_stores.get(doc_id))
                    for doc_id in document_ids
                    if doc_id in self._document_stores
                ]
            else:
                stores_to_search = list(self._document_stores.items())
            
            if not stores_to_search:
                logger.warning("No vector stores available for search")
                return []
            
            loop = asyncio.get_event_loop()
            
            for doc_id, store in stores_to_search:
                if store is None:
                    continue
                
                try:
                    docs_with_scores = await loop.run_in_executor(
                        None,
                        lambda s=store: s.similarity_search_with_score(query, k=top_k)
                    )
                    
                    for doc, score in docs_with_scores:
                        doc.metadata["source_document_id"] = doc_id
                        results.append((doc, score))
                        
                except Exception as e:
                    logger.warning(f"Search failed for document {doc_id}: {str(e)}")
                    continue
            
            results.sort(key=lambda x: x[1])
            results = results[:top_k]
            
            logger.debug(f"Found {len(results)} results for query")
            return results
            
        except Exception as e:
            logger.error(f"Vector search failed: {str(e)}")
            raise
    
    async def search_with_threshold(
        self,
        query: str,
        document_ids: Optional[List[str]] = None,
        top_k: int = None,
        threshold: float = None
    ) -> List[Tuple[Document, float]]:
        threshold = threshold or settings.SIMILARITY_THRESHOLD
        results = await self.search(query, document_ids, top_k)
        
        filtered = [(doc, score) for doc, score in results if score <= threshold]
        return filtered
    
    async def delete_document(self, document_id: str) -> bool:
        try:
            if document_id in self._document_stores:
                del self._document_stores[document_id]
            
            store_path = self._store_path / document_id
            if store_path.exists():
                import shutil
                shutil.rmtree(str(store_path))
            
            if document_id in self._metadata.get("documents", {}):
                del self._metadata["documents"][document_id]
                self._save_metadata()
            
            logger.info(f"Deleted vector store for document: {document_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete vector store: {str(e)}")
            return False
    
    def has_document(self, document_id: str) -> bool:
        return document_id in self._document_stores
    
    def get_stats(self) -> Dict[str, Any]:
        return {
            "store_type": self._store_type,
            "documents_indexed": len(self._document_stores),
            "total_chunks": sum(
                meta.get("chunk_count", 0)
                for meta in self._metadata.get("documents", {}).values()
            ),
            "store_path": str(self._store_path)
        }


vector_store_service = VectorStoreService()


async def get_vector_store() -> VectorStoreService:
    if not vector_store_service._initialized:
        await vector_store_service.initialize()
    return vector_store_service
