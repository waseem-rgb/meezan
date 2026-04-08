# Meezan Judicial System - RUNBOOK

## Quick Start

### 1. Start Backend

```bash
cd backend
source .venv/bin/activate  # or: python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
uvicorn app.main:app --reload --reload-dir app --reload-exclude ".venv/*" --port 8010
```

Backend will be available at: http://127.0.0.1:8010

### 2. Start Frontend

```bash
cd frontend
npm install  # first time only
npm run dev
```

Frontend will be available at: http://localhost:3000

### 3. Seed Demo Data (First Time)

```bash
cd scripts
./seed_demo.sh
```

Or manually:
```bash
cd scripts
python generate_demo_pdfs.py  # Creates Arabic case PDFs
curl -X POST http://127.0.0.1:8010/api/admin/reindex -H "x-role: admin"  # Index them
```

---

## Verification Commands

### 1. Health Check
```bash
curl -s http://127.0.0.1:8010/health
# Expected: {"status": "healthy", ...}
```

### 2. List Cases
```bash
curl -s http://127.0.0.1:8010/api/cases?limit=5
# Expected: {"cases": [...], "total": N, "language": "ar"}
```

### 3. Reindex (Admin)
```bash
curl -s -X POST http://127.0.0.1:8010/api/admin/reindex -H "x-role: admin"
# Expected: {"success": true, "cases_processed": N, "total_chunks": N, ...}
```

### 4. Chat (Arabic)
```bash
curl -s -X POST http://127.0.0.1:8010/api/chat \
  -H "Content-Type: application/json" \
  -H "x-role: magistrate" \
  -d '{"case_id":"UAE-CASE-0001","question":"ما هي وقائع القضية؟","lang":"ar"}'
# Expected: {"answer":[{"text":"...","citations":[...]}], "confidence":"low|medium|high"}
```

### 5. Debug Info
```bash
curl -s http://127.0.0.1:8010/api/debug
# Expected: {"demo_mode": true, "total_cases": N, "total_chunks": N, ...}
```

---

## Demo Mode

The system runs in **DEMO_MODE=true** by default, which means:
- No authentication required for the main flow
- Admin endpoints work with `x-role: admin` header

To disable demo mode (for production):
```bash
export DEMO_MODE=false
```

---

## Frontend Test Flow

1. Open http://localhost:3000 → redirects to /dashboard (auto role)
2. Dashboard shows Arabic case list
3. Search by case number or keywords
4. Click any case → Case detail page
5. Click المساعد (Assistant) → Chat page
6. Click a suggested question → auto-sends and returns answer

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /health | Health check |
| GET | /api/cases | List cases |
| GET | /api/cases/{id} | Get case details + summary |
| POST | /api/cases/{id}/summary | Regenerate summary |
| POST | /api/chat | Chat with assistant |
| GET | /api/prompts/summary | Active summary prompt |
| GET | /api/prompts/qa | Active QA prompt |
| POST | /api/admin/reindex | Reindex all cases |
| GET | /api/debug | Debug info (dev only) |

---

## Language Behavior

- **Arabic (ar)** is DEFAULT everywhere
- Chat answer is returned as an array of `answer` items with citations
- English toggle available in header
- Language preference persisted in localStorage

---

## Troubleshooting

### Backend reload gets killed
Use the reload command below to avoid scanning `.venv`:
```bash
uvicorn app.main:app --reload --reload-dir app --reload-exclude ".venv/*" --port 8010
```

### No cases showing
```bash
./scripts/seed_demo.sh
# Or reindex existing PDFs
curl -X POST http://127.0.0.1:8010/api/admin/reindex -H "x-role: admin"
```

### Chat returns "insufficient evidence"
```bash
curl http://127.0.0.1:8010/api/debug
# If total_chunks is 0, run reindex
```

### CORS errors
- Backend allows all origins in DEMO_MODE
- Check frontend is using http://127.0.0.1:8010 (not localhost for backend)
