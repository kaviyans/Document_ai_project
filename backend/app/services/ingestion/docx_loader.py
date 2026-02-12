import asyncio
from typing import List, Dict, Any
from pathlib import Path

from docx import Document
from docx.opc.exceptions import PackageNotFoundError

from app.services.ingestion.base_loader import BaseLoader, DocumentLoadResult, LoadedContent
from app.core.constants import FileType
from app.core.logging import get_logger

logger = get_logger(__name__)


class DOCXLoader(BaseLoader):
    
    supported_types = [FileType.DOCX]
    
    def can_handle(self, file_type: FileType) -> bool:
        return file_type == FileType.DOCX
    
    async def load(self, file_path: str) -> DocumentLoadResult:
        try:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                self._process_docx,
                file_path
            )
            return result
            
        except Exception as e:
            return self._create_error_result(f"Failed to load DOCX: {str(e)}")
    
    def _process_docx(self, file_path: str) -> DocumentLoadResult:
        contents: List[LoadedContent] = []
        metadata: Dict[str, Any] = self._extract_metadata(file_path)
        
        try:
            doc = Document(file_path)
            
            core_props = doc.core_properties
            metadata.update({
                "title": core_props.title or "",
                "author": core_props.author or "",
                "subject": core_props.subject or "",
                "created": str(core_props.created) if core_props.created else "",
                "modified": str(core_props.modified) if core_props.modified else "",
            })
            
            word_count = 0
            current_section = ""
            section_text = []
            section_idx = 0
            
            for para in doc.paragraphs:
                text = para.text.strip()
                
                if not text:
                    continue
                
                if para.style.name.startswith('Heading'):
                    if section_text:
                        combined_text = "\n".join(section_text)
                        word_count += len(combined_text.split())
                        contents.append(LoadedContent(
                            text=combined_text,
                            metadata={"section_index": section_idx},
                            section=current_section or f"Section {section_idx + 1}"
                        ))
                        section_idx += 1
                        section_text = []
                    
                    current_section = text
                else:
                    section_text.append(text)
            
            if section_text:
                combined_text = "\n".join(section_text)
                word_count += len(combined_text.split())
                contents.append(LoadedContent(
                    text=combined_text,
                    metadata={"section_index": section_idx},
                    section=current_section or f"Section {section_idx + 1}"
                ))
            
            if not contents:
                all_text = "\n".join(para.text for para in doc.paragraphs if para.text.strip())
                if all_text:
                    word_count = len(all_text.split())
                    contents.append(LoadedContent(
                        text=all_text,
                        metadata={},
                        section="Document Content"
                    ))
            
            table_contents = self._extract_tables(doc)
            contents.extend(table_contents)
            
            metadata["word_count"] = word_count
            metadata["section_count"] = len(contents)
            metadata["table_count"] = len(doc.tables)
            metadata["paragraph_count"] = len(doc.paragraphs)
            
            self.logger.info(f"Extracted {len(contents)} sections from DOCX: {file_path}")
            
            return DocumentLoadResult(
                success=True,
                contents=contents,
                metadata=metadata
            )
            
        except PackageNotFoundError:
            return self._create_error_result("Invalid or corrupted DOCX file")
        except Exception as e:
            return self._create_error_result(f"DOCX processing error: {str(e)}")
    
    def _extract_tables(self, doc: Document) -> List[LoadedContent]:
        table_contents = []
        
        for table_idx, table in enumerate(doc.tables):
            rows_text = []
            
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                rows_text.append(" | ".join(cells))
            
            if rows_text:
                table_text = "\n".join(rows_text)
                table_contents.append(LoadedContent(
                    text=f"Table {table_idx + 1}:\n{table_text}",
                    metadata={"type": "table", "table_index": table_idx},
                    section=f"Table {table_idx + 1}"
                ))
        
        return table_contents
