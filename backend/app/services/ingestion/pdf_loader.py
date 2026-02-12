import asyncio
from typing import List, Dict, Any
from pathlib import Path
import fitz  # PyMuPDF

from app.services.ingestion.base_loader import BaseLoader, DocumentLoadResult, LoadedContent
from app.core.constants import FileType
from app.core.logging import get_logger

logger = get_logger(__name__)


class PDFLoader(BaseLoader):
    
    supported_types = [FileType.PDF]
    
    def can_handle(self, file_type: FileType) -> bool:
        return file_type == FileType.PDF
    
    async def load(self, file_path: str) -> DocumentLoadResult:
        try:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                self._process_pdf,
                file_path
            )
            return result
            
        except Exception as e:
            return self._create_error_result(f"Failed to load PDF: {str(e)}")
    
    def _process_pdf(self, file_path: str) -> DocumentLoadResult:
        contents: List[LoadedContent] = []
        metadata: Dict[str, Any] = self._extract_metadata(file_path)
        
        try:
            doc = fitz.open(file_path)
            
            pdf_metadata = doc.metadata
            metadata.update({
                "title": pdf_metadata.get("title", ""),
                "author": pdf_metadata.get("author", ""),
                "subject": pdf_metadata.get("subject", ""),
                "creator": pdf_metadata.get("creator", ""),
                "producer": pdf_metadata.get("producer", ""),
                "page_count": doc.page_count,
                "is_encrypted": doc.is_encrypted,
            })
            
            word_count = 0
            
            for page_num in range(doc.page_count):
                page = doc[page_num]
                
                text = page.get_text("text")
                
                if text.strip():
                    word_count += len(text.split())
                    
                    blocks = page.get_text("dict")["blocks"]
                    section = self._extract_section_header(blocks)
                    
                    contents.append(LoadedContent(
                        text=text.strip(),
                        metadata={
                            "page": page_num + 1,
                            "width": page.rect.width,
                            "height": page.rect.height,
                        },
                        page_number=page_num + 1,
                        section=section
                    ))
            
            doc.close()
            
            metadata["word_count"] = word_count
            metadata["extracted_pages"] = len(contents)
            
            self.logger.info(f"Extracted {len(contents)} pages from PDF: {file_path}")
            
            return DocumentLoadResult(
                success=True,
                contents=contents,
                metadata=metadata
            )
            
        except Exception as e:
            return self._create_error_result(f"PDF processing error: {str(e)}")
    
    def _extract_section_header(self, blocks: List[Dict]) -> str:
        try:
            text_blocks = [b for b in blocks if b.get("type") == 0]
            
            if not text_blocks:
                return ""
            
            for block in text_blocks[:3]:
                lines = block.get("lines", [])
                for line in lines:
                    spans = line.get("spans", [])
                    for span in spans:
                        if span.get("size", 0) > 14:
                            text = span.get("text", "").strip()
                            if text and len(text) < 100:
                                return text
            
            return ""
        except Exception:
            return ""


class PDFLoaderWithOCR(PDFLoader):
    
    def _process_pdf(self, file_path: str) -> DocumentLoadResult:
        result = super()._process_pdf(file_path)
        
        if result.success and not result.contents:
            self.logger.info("No text found, attempting OCR...")
            return self._process_with_ocr(file_path)
        
        return result
    
    def _process_with_ocr(self, file_path: str) -> DocumentLoadResult:
        contents: List[LoadedContent] = []
        metadata: Dict[str, Any] = self._extract_metadata(file_path)
        
        try:
            import pytesseract
            from PIL import Image
            import io
            
            doc = fitz.open(file_path)
            metadata["page_count"] = doc.page_count
            metadata["ocr_processed"] = True
            
            for page_num in range(doc.page_count):
                page = doc[page_num]
                
                pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))
                img_data = pix.tobytes("png")
                image = Image.open(io.BytesIO(img_data))
                
                text = pytesseract.image_to_string(image)
                
                if text.strip():
                    contents.append(LoadedContent(
                        text=text.strip(),
                        metadata={"page": page_num + 1, "ocr": True},
                        page_number=page_num + 1
                    ))
            
            doc.close()
            
            return DocumentLoadResult(
                success=True,
                contents=contents,
                metadata=metadata
            )
            
        except ImportError:
            return self._create_error_result("OCR requires pytesseract and PIL libraries")
        except Exception as e:
            return self._create_error_result(f"OCR processing error: {str(e)}")
