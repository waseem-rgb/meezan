# REBUILD RAG

## Ingestion Overview
The ingestion pipeline is deterministic per case and preserves page boundaries:
- Extracts text per page from PDFs.
- Stores extracted pages in `app/storage/cases/{case_id}/{doc_id}_pages.json` for repeatable re-ingestion.
- Splits into paragraphs, removes boilerplate duplicates, then chunks with overlap (default `CHUNK_SIZE=900`, `CHUNK_OVERLAP=200`).
- Builds stable `chunk_id` hashes from `case_id + doc_id + page + index`.
- Stores metadata per chunk: `case_id`, `doc_id`, `filename`, `page_number`, `chunk_id`, offsets, `frequency`.
- Upserts chunks into ChromaDB with case filterable metadata.

Optional OCR fallback:
- Set `ENABLE_OCR_FALLBACK=true` to OCR pages with no extractable text.
- Configure `OCR_LANGUAGE=ara+eng` (default).

## PDF Placement
The rebuild command copies the mounted demo PDFs into expected case folders if missing:
- `/mnt/data/case_02_مطالبة_مالية.pdf` → `backend/app/storage/cases/UAE-CASE-0002/`
- `/mnt/data/case_03_تعويض_حادث.pdf` → `backend/app/storage/cases/UAE-CASE-0003/`

## Rebuild Commands
Run from the backend directory.

```bash
# Rebuild all cases
python -m app.rag.rebuild --all

# Rebuild a single case by numeric ID or full case_id
python -m app.rag.rebuild --case 0002
python -m app.rag.rebuild --case UAE-CASE-0002

# One-off ingest from a PDF path
python -m app.rag.rebuild --case UAE-CASE-0002 --pdf /path/to/file.pdf
```

## Validate Retrieval
Use the RAG debug endpoint to inspect top chunks.

```bash
curl -s "http://127.0.0.1:8010/api/rag/debug?case_id=0002&q=طلبات المدعي&k=5"
```

Expected fields:
- `doc_count`
- `chunk_count`
- `retrieved_chunks[]` with `chunk_id`, `doc_id`, `filename`, `page_number`, `score`, `text`

## Deterministic Storage Locations
- ChromaDB: `backend/app/storage/chroma`
- Case PDFs + metadata: `backend/app/storage/cases/{case_id}/`
- Extracted pages cache: `backend/app/storage/cases/{case_id}/{doc_id}_pages.json`

## OpenAI Usage
By default, OpenAI chat is disabled. To enable LLM-based extraction/translation:

```bash
export USE_OPENAI_CHAT=true
export OPENAI_API_KEY=sk-...
```

If OpenAI is disabled, summaries fall back to evidence-only extraction from retrieved chunks.
