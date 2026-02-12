from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
import time

from app.core.config import settings
from app.core.logging import get_logger
from app.api.v1.router import api_router
from app.services.storage.mongodb import mongodb_service
from app.services.embeddings.embedder import embedding_service
from app.services.embeddings.vector_store import vector_store_service
from app.services.llm.groq_client import groq_client

logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")
    
    try:
        await mongodb_service.connect()
        logger.info("MongoDB connected")
        
        await embedding_service.initialize()
        logger.info("Embedding service initialized")
        
        await vector_store_service.initialize()
        logger.info("Vector store initialized")
        
        if settings.GROQ_API_KEY:
            await groq_client.initialize()
            logger.info("Groq LLM client initialized")
        else:
            logger.warning("GROQ_API_KEY not set - LLM features will not work")
        
    except Exception as e:
        logger.error(f"Startup error: {str(e)}")
        raise
    
    yield
    
    logger.info("Shutting down application")
    await mongodb_service.disconnect()


app = FastAPI(
    title=settings.APP_NAME,
    description="""
    AI Document Assistant API
    
    A production-ready AI application for document-based Q&A.
    
    ## Features
    
    - **Document Upload**: Support for PDF, DOCX, TXT, CSV, and Excel files
    - **Intelligent Querying**: Automatic intent detection and routing
    - **RAG for Text**: Retrieval-augmented generation for text documents
    - **Exact Data Queries**: Pandas-based calculations for structured data
    - **Anti-Hallucination**: Strict grounding in uploaded documents
    
    ## Supported File Types
    
    - PDF documents
    - Word documents (.docx)
    - Plain text files (.txt)
    - CSV files
    - Excel files (.xls, .xlsx)
    """,
    version=settings.APP_VERSION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    response.headers["X-Process-Time"] = str(round(process_time * 1000, 2))
    return response


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.error(f"Unhandled exception: {str(exc)}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "error": "Internal server error",
            "detail": str(exc) if settings.DEBUG else "An unexpected error occurred"
        }
    )


app.include_router(api_router, prefix=settings.API_V1_PREFIX)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )
