# AI Document Assistant

A production-ready AI application for document-based question answering. Upload documents (PDF, DOCX, TXT, CSV, Excel) and receive accurate, grounded responses powered by Groq LLM.

---

## Project Overview

AI Document Assistant is an AI-driven system designed to enable reliable question answering over user-uploaded documents. The application supports multiple document formats and ensures responses are strictly grounded in the provided data, minimizing hallucinations.

The system combines Retrieval-Augmented Generation (RAG) for textual content with Pandas-based computation for structured datasets such as CSV and Excel files.

---

## Key Features

- Multi-format document support: PDF, DOCX, TXT, CSV, XLS, XLSX  
- Grounded responses based only on uploaded documents
- Intelligent query routing between text and data handlers  
- Asynchronous FastAPI backend for performance and scalability  
- Semantic search via FAISS vector stores  
- Embeddings powered by HuggingFace models  
- File validation, MIME checking, and input sanitization  

---

## Technical Overview / Architecture

```

┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   React.js      │────▶│   FastAPI       │────▶│   Groq LLM      │
│   Frontend      │     │   Backend       │     │   (LLaMA 3.1)   │
└─────────────────┘     └─────────────────┘     └─────────────────┘
│
┌───────────────────┼───────────────────┐
▼                   ▼                   ▼
┌──────────┐       ┌──────────┐       ┌──────────┐
│ MongoDB  │       │  FAISS   │       │ File     │
│ Database │       │  Vector  │       │ Storage  │
└──────────┘       └──────────┘       └──────────┘

````

### Core Components

- **Frontend**: React-based UI for document upload and querying  
- **Backend**: FastAPI service handling ingestion, embeddings, and query logic  
- **LLM Layer**: Groq-hosted LLaMA model for response generation  
- **Vector Store**: FAISS for semantic retrieval  
- **Database**: MongoDB for metadata and session management  
- **Data Engine**: Pandas for structured data operations  

---

## Setup & Run Instructions

### Prerequisites

- Python 3.11 or higher  
- Node.js 18 or higher  
- MongoDB instance  
- Groq API Key  

---

### Step 1: Git Clone 

```bash
git clone https://github.com/yourusername/ai-document-assistant.git
cd ai-document-assistant

cp backend/.env.example backend/.env
# Add GROQ_API_KEY to .env

````

Services:

* Frontend: [http://localhost](http://localhost)
* Backend API: [http://localhost:8000/docs](http://localhost:8000/docs)

---

### Step 2: Manual Setup

#### Backend

```bash
cd backend

python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

pip install -r requirements.txt

cp .env.example .env
# Configure environment variables

uvicorn app.main:app --reload
```

---

#### Frontend

```bash
cd frontend

npm install
npm run dev
```

---

## API Reference

### Upload Document

```
POST /api/v1/upload
Content-Type: multipart/form-data
```

---

### Query Documents

```
POST /api/v1/query
Content-Type: application/json
```

Example request:

```json
{
  "query": "What are the total sales?",
  "document_ids": ["doc_id_1"],
  "session_id": "session_123"
}
```

---

### Other Endpoints

* `GET /api/v1/documents`
* `DELETE /api/v1/documents/{document_id}`
* `GET /api/v1/health`

---

## Configuration

| Variable          | Description                 | Default                   |
| ----------------- | --------------------------- | ------------------------- |
| GROQ_API_KEY      | Groq API key (required)     | —                         |
| GROQ_MODEL        | LLM model                   | llama-3.1-70b-versatile   |
| MONGODB_URL       | MongoDB connection string   | mongodb://localhost:27017 |
| VECTOR_STORE_TYPE | Vector store backend        | faiss                     |
| CHUNK_SIZE        | Text chunk size             | 1000                      |
| MAX_FILE_SIZE     | Maximum upload size (bytes) | 52428800                  |

---

## Key Design Decisions

* **Grounded Response Strategy**
  All responses are constrained to retrieved document context to reduce hallucinations.

* **Hybrid Query Engine**
  Textual queries use RAG pipelines, while structured data queries use Pandas for deterministic computation.

* **Intent-Based Routing**
  Queries are automatically classified and routed to appropriate processing modules.

* **Vector-Based Retrieval**
  Semantic similarity search improves accuracy compared to keyword-based matching.

* **Asynchronous Backend**
  FastAPI async architecture ensures scalability under concurrent usage.

* **Security-First Ingestion**
  Strict file validation and sanitization guard against malformed inputs.

---

## Project Structure

```
ai-document-assistant/
├── backend/
├── app
│   ├── agents
│   │   ├── __init__.py
│   │   ├── excel_agent.py
│   │   ├── intent_router_agent.py
│   │   ├── rag_agent.py
│   │   └── safety_agent.py
│   ├── api
│   │   ├── v1
│   │   │   ├── routes
│   │   │   │   ├── __init__.py
│   │   │   │   ├── documents.py
│   │   │   │   ├── health.py
│   │   │   │   ├── query.py
│   │   │   │   └── upload.py
│   │   │   ├── __init__.py
│   │   │   └── router.py
│   │   └── __init__.py
│   ├── background
│   │   ├── __init__.py
│   │   └── tasks.py
│   ├── core
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── constants.py
│   │   ├── logging.py
│   │   └── security.py
│   ├── models
│   │   ├── mongo
│   │   │   ├── __init__.py
│   │   │   ├── chat_model.py
│   │   │   └── document_model.py
│   │   ├── schemas
│   │   │   ├── __init__.py
│   │   │   ├── query_schema.py
│   │   │   ├── response_schema.py
│   │   │   └── upload_schema.py
│   │   └── __init__.py
│   ├── services
│   │   ├── embeddings
│   │   │   ├── __init__.py
│   │   │   ├── embedder.py
│   │   │   └── vector_store.py
│   │   ├── ingestion
│   │   │   ├── __init__.py
│   │   │   ├── base_loader.py
│   │   │   ├── csv_loader.py
│   │   │   ├── docx_loader.py
│   │   │   ├── excel_loader.py
│   │   │   ├── pdf_loader.py
│   │   │   └── text_loader.py
│   │   ├── llm
│   │   │   ├── __init__.py
│   │   │   ├── groq_client.py
│   │   │   └── prompts.py
│   │   ├── query
│   │   │   ├── __init__.py
│   │   │   ├── excel_query_service.py
│   │   │   ├── mixed_query_service.py
│   │   │   ├── router.py
│   │   │   └── text_rag_service.py
│   │   ├── storage
│   │   │   ├── __init__.py
│   │   │   ├── file_storage.py
│   │   │   └── mongodb.py
│   │   └── __init__.py
│   ├── __init__.py
│   └── main.py
├── .env.example
├── main.py
└── requirements.txt
```

