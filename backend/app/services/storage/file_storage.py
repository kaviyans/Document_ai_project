import os
import shutil
import aiofiles
import aiofiles.os
from pathlib import Path
from typing import Optional, Tuple
from datetime import datetime
import uuid
import pickle

from fastapi import UploadFile

from app.core.config import settings
from app.core.logging import get_logger
from app.core.constants import FileType, STRUCTURED_FILE_TYPES

logger = get_logger(__name__)


class FileStorageService:
    
    def __init__(self):
        self.upload_dir = Path(settings.UPLOAD_DIR)
        self.dataframe_cache_dir = self.upload_dir / "dataframe_cache"
        self._ensure_directories()
    
    def _ensure_directories(self) -> None:
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.dataframe_cache_dir.mkdir(parents=True, exist_ok=True)
        
        for file_type in FileType:
            (self.upload_dir / file_type.value).mkdir(exist_ok=True)
        
        logger.info(f"Storage directories initialized at {self.upload_dir}")
    
    def _generate_storage_filename(self, original_filename: str, file_type: FileType) -> str:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_id = uuid.uuid4().hex[:8]
        extension = Path(original_filename).suffix
        return f"{timestamp}_{unique_id}{extension}"
    
    async def save_file(
        self,
        file: UploadFile,
        file_type: FileType,
        original_filename: str
    ) -> Tuple[str, int]:
        try:
            storage_filename = self._generate_storage_filename(original_filename, file_type)
            
            type_dir = self.upload_dir / file_type.value
            storage_path = type_dir / storage_filename
            
            content = await file.read()
            file_size = len(content)
            
            async with aiofiles.open(storage_path, 'wb') as f:
                await f.write(content)
            
            await file.seek(0)
            
            logger.info(f"Saved file to {storage_path} ({file_size} bytes)")
            return str(storage_path), file_size
            
        except Exception as e:
            logger.error(f"Error saving file: {str(e)}")
            raise
    
    async def read_file(self, storage_path: str) -> bytes:
        try:
            async with aiofiles.open(storage_path, 'rb') as f:
                content = await f.read()
            return content
        except FileNotFoundError:
            logger.error(f"File not found: {storage_path}")
            raise
        except Exception as e:
            logger.error(f"Error reading file {storage_path}: {str(e)}")
            raise
    
    async def delete_file(self, storage_path: str) -> bool:
        try:
            path = Path(storage_path)
            if path.exists():
                await aiofiles.os.remove(storage_path)
                logger.info(f"Deleted file: {storage_path}")
                return True
            return False
        except Exception as e:
            logger.error(f"Error deleting file {storage_path}: {str(e)}")
            return False
    
    def get_file_path(self, storage_path: str) -> Path:
        return Path(storage_path)
    
    async def file_exists(self, storage_path: str) -> bool:
        return Path(storage_path).exists()
    
    async def save_dataframe(self, df, document_id: str) -> str:
        try:
            cache_path = self.dataframe_cache_dir / f"{document_id}.pkl"
            
            async with aiofiles.open(cache_path, 'wb') as f:
                pickle_data = pickle.dumps(df)
                await f.write(pickle_data)
            
            logger.info(f"Cached DataFrame for document {document_id}")
            return str(cache_path)
            
        except Exception as e:
            logger.error(f"Error caching DataFrame: {str(e)}")
            raise
    
    async def load_dataframe(self, cache_path: str):
        try:
            async with aiofiles.open(cache_path, 'rb') as f:
                pickle_data = await f.read()
            
            import pandas as pd
            df = pickle.loads(pickle_data)
            return df
            
        except FileNotFoundError:
            logger.error(f"Cached DataFrame not found: {cache_path}")
            raise
        except Exception as e:
            logger.error(f"Error loading DataFrame: {str(e)}")
            raise
    
    async def delete_dataframe_cache(self, document_id: str) -> bool:
        cache_path = self.dataframe_cache_dir / f"{document_id}.pkl"
        if cache_path.exists():
            await aiofiles.os.remove(str(cache_path))
            return True
        return False
    
    def get_storage_stats(self) -> dict:
        total_size = 0
        file_count = 0
        
        for root, dirs, files in os.walk(self.upload_dir):
            for file in files:
                file_path = os.path.join(root, file)
                total_size += os.path.getsize(file_path)
                file_count += 1
        
        return {
            "total_files": file_count,
            "total_size_bytes": total_size,
            "total_size_mb": round(total_size / (1024 * 1024), 2),
            "upload_directory": str(self.upload_dir)
        }


file_storage_service = FileStorageService()


def get_file_storage() -> FileStorageService:
    return file_storage_service
