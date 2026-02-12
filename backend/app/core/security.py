import hashlib
import magic
import re
from pathlib import Path
from typing import Optional, Tuple
from fastapi import UploadFile, HTTPException, status

from app.core.config import settings
from app.core.constants import MIME_TYPE_MAP, FILE_EXTENSION_MAP, FileType
from app.core.logging import get_logger

logger = get_logger(__name__)


class SecurityValidator:
    
    DANGEROUS_PATTERNS = [
        r'=\s*cmd\s*\|',
        r'=\s*\|',
        r'@sum\s*\(',
        r'=\s*hyperlink\s*\(',
        r'<script',
        r'javascript:',
        r'vbscript:',
        r'data:text/html',
        r'on\w+\s*=',
    ]
    
    def __init__(self):
        self.max_file_size = settings.MAX_FILE_SIZE_MB * 1024 * 1024
        self.allowed_mimes = set(settings.ALLOWED_FILE_TYPES)
    
    async def validate_file(self, file: UploadFile) -> Tuple[bool, str, Optional[FileType]]:
        try:
            if not file.filename:
                return False, "Filename is required", None
            
            sanitized_name = self.sanitize_filename(file.filename)
            if not sanitized_name:
                return False, "Invalid filename", None
            
            extension = Path(sanitized_name).suffix.lower()
            if extension not in FILE_EXTENSION_MAP:
                return False, f"File type {extension} is not supported", None
            
            file_type = FILE_EXTENSION_MAP[extension]
            
            content = await file.read()
            await file.seek(0)
            
            if len(content) > self.max_file_size:
                return False, f"File size exceeds {settings.MAX_FILE_SIZE_MB}MB limit", None
            
            mime_type = magic.from_buffer(content, mime=True)
            
            if extension == ".csv" and mime_type == "text/plain":
                mime_type = "text/csv"
            
            if mime_type not in self.allowed_mimes:
                logger.warning(f"Rejected file with MIME type: {mime_type}")
                return False, f"File type {mime_type} is not allowed", None
            
            if file_type in {FileType.CSV, FileType.TXT}:
                try:
                    text_content = content.decode('utf-8', errors='ignore')
                    if self._contains_dangerous_patterns(text_content):
                        return False, "File contains potentially dangerous content", None
                except Exception:
                    pass
            
            if len(content) == 0:
                return False, "File is empty", None
            
            logger.info(f"File validated successfully: {sanitized_name}")
            return True, "File is valid", file_type
            
        except Exception as e:
            logger.error(f"File validation error: {str(e)}")
            return False, f"Validation error: {str(e)}", None
    
    def sanitize_filename(self, filename: str) -> str:
        filename = Path(filename).name
        
        filename = re.sub(r'[<>:"/\\|?*\x00-\x1f]', '_', filename)
        
        filename = filename.strip(' .')
        
        if len(filename) > 255:
            name, ext = Path(filename).stem, Path(filename).suffix
            filename = name[:255 - len(ext)] + ext
        
        return filename
    
    def _contains_dangerous_patterns(self, content: str) -> bool:
        content_lower = content.lower()
        for pattern in self.DANGEROUS_PATTERNS:
            if re.search(pattern, content_lower, re.IGNORECASE):
                logger.warning(f"Dangerous pattern detected: {pattern}")
                return True
        return False
    
    def sanitize_query(self, query: str) -> str:
        if not query:
            return ""
        
        query = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', query)
        
        max_length = 2000
        if len(query) > max_length:
            query = query[:max_length]
        
        query = re.sub(r'<script[^>]*>.*?</script>', '', query, flags=re.IGNORECASE | re.DOTALL)
        
        return query.strip()
    
    def compute_file_hash(self, content: bytes) -> str:
        return hashlib.sha256(content).hexdigest()


security_validator = SecurityValidator()


async def validate_upload(file: UploadFile) -> Tuple[str, FileType]:
    is_valid, message, file_type = await security_validator.validate_file(file)
    
    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=message
        )
    
    sanitized_name = security_validator.sanitize_filename(file.filename)
    return sanitized_name, file_type
