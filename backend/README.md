# Meezan Backend - نظام ميزان

UAE Judicial Case RAG System - Backend API

## Quick Start

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8015
```

## API Endpoints

### Health
- `GET /health` - System health check

### Cases
- `GET /api/cases` - List all cases (with optional `?q=` search)
- `GET /api/cases/:case_id` - Get case details with structured summary
- `POST /api/cases/:case_id/summary` - Regenerate structured summary
- `GET /api/cases/:case_id/rag_debug` - RAG debug (dev-only)

### Chat (Requires `x-role` header)
- `POST /api/chat` - Grounded RAG chat
  - Body: `{ "case_id": "...", "question": "...", "lang": "ar|en" }`

### Admin (Requires `x-role: admin`)
- `POST /api/admin/upload` - Upload PDF (multipart form)
- `POST /api/admin/reindex` - Reindex all cases
- `GET /api/admin/stats` - System statistics
- `DELETE /api/admin/cases/:case_id` - Delete a case

## Role-Based Access

Send `x-role` header with requests:
- `magistrate` - Full access (view + chat)
- `clerk` - View only (no chat)
- `admin` - Full access + admin functions

## Response Schema

Chat responses follow this strict schema:

```json
{
  "answer": "Answer in selected language",
  "citations": [
    {
      "source": "doc-id",
      "page": 1,
      "chunk_id": "chunk-id"
    }
  ],
  "missing": [
    {
      "needed": "Document needed",
      "why_needed": "Why it is required"
    }
  ],
  "confidence": "low|medium|high"
}
```

## No Evidence Policy

If evidence is insufficient, the system returns:
- Arabic: "لا توجد أدلة كافية في الملف للإجابة على هذا السؤال."
- English: "There is insufficient evidence in the file to answer this question."

## Configuration

See `.env.example` for all configuration options.

Key settings:
- `OPENAI_API_KEY` - OpenAI API key
- `USE_OPENAI_CHAT` - Enable LLM-based extraction/translation (default: false)
- `CHUNK_SIZE` - Text chunk size (default: 900)
- `TOP_K_RETRIEVAL` - Number of chunks to retrieve (default: 10)
