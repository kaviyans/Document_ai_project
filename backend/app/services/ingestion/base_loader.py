from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from app.core.constants import FileType
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class LoadedContent:
    
    text: str
    metadata: Dict[str, Any]
    page_number: Optional[int] = None
    section: Optional[str] = None


@dataclass
class DocumentLoadResult:
    
    success: bool
    contents: List[LoadedContent]
    metadata: Dict[str, Any]
    error_message: Optional[str] = None
    
    @property
    def full_text(self) -> str:
        return "\n\n".join(content.text for content in self.contents)
    
    @property
    def total_pages(self) -> int:
        return len(self.contents)


class BaseLoader(ABC):
    
    supported_types: List[FileType] = []
    
    def __init__(self):
        self.logger = get_logger(self.__class__.__name__)
    
    @abstractmethod
    async def load(self, file_path: str) -> DocumentLoadResult:
        pass
    
    @abstractmethod
    def can_handle(self, file_type: FileType) -> bool:
        pass
    
    def _create_error_result(self, error_message: str) -> DocumentLoadResult:
        self.logger.error(error_message)
        return DocumentLoadResult(
            success=False,
            contents=[],
            metadata={},
            error_message=error_message
        )
    
    def _extract_metadata(self, file_path: str) -> Dict[str, Any]:
        from pathlib import Path
        import os
        
        path = Path(file_path)
        return {
            "filename": path.name,
            "extension": path.suffix,
            "size_bytes": os.path.getsize(file_path),
        }
