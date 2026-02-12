from enum import Enum


class FileType(str, Enum):
    PDF = "pdf"
    DOCX = "docx"
    TXT = "txt"
    CSV = "csv"
    XLS = "xls"
    XLSX = "xlsx"


class QueryIntent(str, Enum):
    TEXT_DOCUMENT_QUERY = "text_document_query"
    EXCEL_QUERY = "excel_query"
    MIXED_QUERY = "mixed_query"
    METADATA_QUERY = "metadata_query"


class DocumentStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ConfidenceLevel(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


FILE_EXTENSION_MAP = {
    ".pdf": FileType.PDF,
    ".docx": FileType.DOCX,
    ".txt": FileType.TXT,
    ".csv": FileType.CSV,
    ".xls": FileType.XLS,
    ".xlsx": FileType.XLSX,
}

MIME_TYPE_MAP = {
    "application/pdf": FileType.PDF,
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": FileType.DOCX,
    "text/plain": FileType.TXT,
    "text/csv": FileType.CSV,
    "application/vnd.ms-excel": FileType.XLS,
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": FileType.XLSX,
}

STRUCTURED_FILE_TYPES = {FileType.CSV, FileType.XLS, FileType.XLSX}

TEXT_FILE_TYPES = {FileType.PDF, FileType.DOCX, FileType.TXT}

MAX_PREVIEW_ROWS = 100

EXCEL_KEYWORDS = [
    "sum", "average", "total", "count", "calculate", "filter",
    "sort", "group", "aggregate", "minimum", "maximum", "mean",
    "median", "row", "column", "cell", "spreadsheet", "table",
    "data", "value", "number", "amount", "quantity", "price",
    "sales", "revenue", "cost", "profit", "percentage", "ratio"
]

TEXT_KEYWORDS = [
    "explain", "describe", "what is", "who is", "when", "where",
    "why", "how", "summarize", "summary", "extract", "find",
    "search", "content", "text", "paragraph", "section", "page",
    "chapter", "document", "report", "article", "policy", "procedure"
]

ERROR_MESSAGES = {
    "file_not_found": "The requested document was not found.",
    "unsupported_file": "This file type is not supported.",
    "file_too_large": "The file exceeds the maximum allowed size.",
    "processing_failed": "Failed to process the document.",
    "query_failed": "Failed to process your query.",
    "no_data_found": "The requested information is not present in the uploaded data.",
    "ambiguous_query": "Your query is ambiguous. Please be more specific.",
    "missing_document": "Please upload a document before querying.",
    "invalid_operation": "This operation is not allowed on the current data.",
}

SUCCESS_MESSAGES = {
    "upload_success": "Document uploaded successfully.",
    "delete_success": "Document deleted successfully.",
    "processing_started": "Document processing started.",
}
