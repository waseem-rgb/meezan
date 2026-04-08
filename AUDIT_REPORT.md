# AUDIT REPORT (Phase A - UPDATED 2026-02-20)

## ✅ FIX STATUS: ALL 23 E2E TESTS PASSING

### Root Cause Identified & Fixed
**Problem:** Arabic text extracted from PDFs used Arabic Presentation Forms (U+FB50-FDFF, U+FE70-FEFF) which are visual-order representations. Keywords like "طلبات المدعي", "الوقائع" were not searchable.

**Fix Applied:** Updated [`backend/app/utils/text_cleaner.py`](backend/app/utils/text_cleaner.py) with:
1. `has_presentation_forms()` - Detects visual-order Arabic text
2. Enhanced `fix_visual_order_arabic()` - Normalizes presentation forms → standard Arabic, then reverses character/word order to logical RTL
3. Updated `clean_arabic()` - Applies visual order fix before other normalization

**Before Fix:**
```
Raw: ﺔﻴﻧﺪﻣ ﺓﺮﺋﺍﺩ (presentation forms)
Keywords found: 0/10
```

**After Fix:**
```
Cleaned: دائرة مدنية (standard Arabic)
Keywords found: 8/10 ✓
```

### Test Results (2026-02-20)
- Total: 23 tests
- Passed: 23 ✓
- Failed: 0
- Duration: 5.0s

---

## Repo Tree (max depth 5)
- `backend/` (FastAPI)
- `frontend/` (Next.js App Router)
- `app/storage/` (case PDFs, cached summaries, Chroma persistence)
- `scripts/` (test-e2e etc.)

## Frontend Stack + Language Toggle
- Framework: Next.js (App Router). Evidence: `frontend/app/` and `frontend/package.json`.
- Language toggle state: `frontend/lib/useLanguage.ts` stores `meezan_language` in localStorage, applies `document.documentElement.lang`, `dir`, and body font classes.
- i18n dictionary: `frontend/lib/i18n.ts`, used by pages and `frontend/components/Header.tsx`.
- API language propagation: `frontend/lib/api.ts` sends `x-lang` header and `lang` query params.

## Backend Framework + Entrypoint
- Framework: FastAPI. Entrypoint: `backend/app/main.py`.
- Backend port config: `backend/app/config.py` (`backend_port` defaults to 8010).

## Endpoints (Summary/Chat/Toggle-related)
- Cases list/search: `GET /api/cases`, `GET /api/cases/search` (`backend/app/api/cases.py`).
- Case detail: `GET /api/cases/{case_id}` (`backend/app/api/cases.py`).
- Summary: `GET /api/cases/{case_id}/summary`, `POST /api/cases/{case_id}/summary` (`backend/app/api/cases.py`).
- Chat: `POST /api/chat` (`backend/app/api/chat.py`).
- Translate (chat history): `POST /api/translate` (`backend/app/api/translate.py`).
- Prompts: `GET /api/prompts/summary`, `GET /api/prompts/qa` (`backend/app/api/prompts.py`).
- RAG debug: `GET /api/rag/debug`, `GET /api/cases/{case_id}/rag_debug`, `GET /debug/rag/case/{case_id}` (`backend/app/api/debug.py`, `backend/app/api/cases.py`).

## RAG Ingestion Pipeline
- Extraction: `backend/app/utils/pdf_extract.py` with optional OCR fallback via `backend/app/utils/ocr.py` and flags `ENABLE_OCR_FALLBACK`, `OCR_LANGUAGE` in `backend/app/config.py`.
- Preprocess + Dedup + Boilerplate filtering: `backend/app/rag/ingest.py` (`split_paragraphs`, `dedupe_paragraphs`, `BOILERPLATE_PATTERNS`).
- Chunking: paragraph-grouped with overlap in `backend/app/rag/ingest.py` (`chunk_paragraphs`).
- Embeddings + Vector DB: Chroma persistent store in `./app/storage/chroma` with `paraphrase-multilingual-MiniLM-L12-v2` when OpenAI embeddings are off (`backend/app/rag/ingest.py`).
- Metadata storage: per doc metadata JSON and cached pages JSON in `app/storage/cases/<case_id>/`.

## RAG Retrieval + Summary/Chat Flow
- Retrieval: `backend/app/rag/retrieve.py` using Chroma, optional query rewrite, rerank, and case filtering.
- Summary: `backend/app/rag/summary.py` with per-section retrieval and prompt (`backend/app/rag/prompts.py`).
- Chat: `backend/app/api/chat.py` uses retrieval, RAG prompt (`backend/app/rag/prompts.py`), returns structured JSON.

## Saved Artifacts / Indices
- Case summaries cached: `app/storage/cases/<case_id>/case_summary.json`.
- Page cache: `app/storage/cases/<case_id>/<doc_id>_pages.json`.
- Vector index: `app/storage/chroma/`.

## Debug Mode Status (Current)
- Summary: supports `?debug=true` on `/api/cases/{case_id}/summary` (returns debug payload and timing headers) — see `backend/app/api/cases.py` and `backend/app/rag/summary.py`.
- Chat: supports `?debug=true` on `/api/chat` (returns debug payload and timing headers) — see `backend/app/api/chat.py`.
- RAG retrieval debug: `/api/rag/debug?case_id=...&q=...`.

## Gaps vs requested debug fields
- **Missing** explicit dedup stats (raw paragraphs vs unique) in summary/chat debug payload.
- **Missing** timing breakdown for embed/rerank in summary/chat debug payload (current headers: parse/retrieval/llm/total only).

