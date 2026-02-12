import asyncio
import aiofiles
from typing import List, Dict, Any
from pathlib import Path
import chardet

from app.services.ingestion.base_loader import BaseLoader, DocumentLoadResult, LoadedContent
from app.core.constants import FileType
from app.core.logging import get_logger

logger = get_logger(__name__)


class TextLoader(BaseLoader):
    
    supported_types = [FileType.TXT]
    
    def can_handle(self, file_type: FileType) -> bool:
        return file_type == FileType.TXT
    
    async def load(self, file_path: str) -> DocumentLoadResult:
        try:
            encoding = await self._detect_encoding(file_path)
            
            async with aiofiles.open(file_path, 'r', encoding=encoding, errors='ignore') as f:
                content = await f.read()
            
            metadata = self._extract_metadata(file_path)
            metadata["encoding"] = encoding
            metadata["word_count"] = len(content.split())
            metadata["line_count"] = content.count('\n') + 1
            metadata["char_count"] = len(content)
            
            contents = self._split_into_sections(content)
            
            self.logger.info(f"Loaded text file with {len(contents)} sections: {file_path}")
            
            return DocumentLoadResult(
                success=True,
                contents=contents,
                metadata=metadata
            )
            
        except Exception as e:
            return self._create_error_result(f"Failed to load text file: {str(e)}")
    
    async def _detect_encoding(self, file_path: str) -> str:
        try:
            async with aiofiles.open(file_path, 'rb') as f:
                raw = await f.read(10000)
            
            result = chardet.detect(raw)
            encoding = result['encoding'] or 'utf-8'
            
            self.logger.debug(f"Detected encoding: {encoding} (confidence: {result.get('confidence', 0)})")
            return encoding
            
        except Exception:
            return 'utf-8'
    
    def _split_into_sections(self, content: str) -> List[LoadedContent]:
        contents: List[LoadedContent] = []
        
        paragraphs = content.split('\n\n')
        
        if len(paragraphs) <= 3:
            contents.append(LoadedContent(
                text=content.strip(),
                metadata={"type": "full_document"},
                section="Document Content"
            ))
            return contents
        
        current_section_text = []
        section_idx = 0
        current_header = ""
        
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
            
            is_header = (
                len(para) < 100 and
                '\n' not in para and
                (para.isupper() or para.endswith(':') or para.startswith('#'))
            )
            
            if is_header and current_section_text:
                combined = "\n\n".join(current_section_text)
                contents.append(LoadedContent(
                    text=combined,
                    metadata={"section_index": section_idx},
                    section=current_header or f"Section {section_idx + 1}"
                ))
                section_idx += 1
                current_section_text = []
                current_header = para.strip('#: ')
            else:
                current_section_text.append(para)
        
        if current_section_text:
            combined = "\n\n".join(current_section_text)
            contents.append(LoadedContent(
                text=combined,
                metadata={"section_index": section_idx},
                section=current_header or f"Section {section_idx + 1}"
            ))
        
        return contents
