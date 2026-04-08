# 🏛️ Meezan - نظام ميزان القضائي

**UAE-Grade Judicial Case RAG System**

نظام البحث والاسترجاع الذكي للقضايا القانونية في دولة الإمارات العربية المتحدة

![Arabic First](https://img.shields.io/badge/Arabic-First-green)
![Evidence Only](https://img.shields.io/badge/Evidence-Only-blue)
![No Hallucination](https://img.shields.io/badge/No-Hallucination-red)

---

## 🌟 Features

- **Arabic-First UI** - العربية هي اللغة الأساسية مع دعم الإنجليزية
- **Grounded Retrieval** - Answers ONLY from retrieved evidence, never hallucinated
- **Strict Citations** - Every claim backed by document references
- **Role-Based Access** - Magistrate, Clerk, Admin permissions
- **UAE-Grade UX** - Premium government-style interface

## 📋 System Requirements

- Python 3.10+
- Node.js 18+
- macOS / Linux

## 🔑 OpenAI Configuration (Optional)

If you want the assistant to rewrite answers with structured formatting:

- `OPENAI_API_KEY`
- `OPENAI_CHAT_MODEL` (e.g., `gpt-4o-mini`)

If the key is not set, the system falls back to a deterministic evidence-only response.

## 🚀 Quick Start

### 1. Setup Backend & Generate Demo Data

```bash
# Make seed script executable
chmod +x scripts/seed_demo.sh

# Run setup (creates venv, installs deps, generates PDFs, indexes data)
./scripts/seed_demo.sh
```

### 2. Start Backend Server

```bash
cd backend
source venv/bin/activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8010
```

Backend will be available at: http://localhost:8010
API Docs (Swagger): http://localhost:8010/docs

### 3. Start Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend will be available at: http://localhost:3000

## 📁 Project Structure

```
Meezan/
├── backend/
│   ├── app/
│   │   ├── api/           # API endpoints (health, cases, chat, admin)
│   │   ├── rag/           # RAG components (ingest, retrieve, prompts)
│   │   ├── utils/         # Utilities (pdf_extract, ocr, lang)
│   │   ├── storage/       # PDF & ChromaDB storage
│   │   ├── config.py      # Configuration
│   │   └── main.py        # FastAPI app
│   ├── tests/
│   │   └── smoke.py       # Smoke tests
│   └── requirements.txt
├── frontend/
│   ├── app/               # Next.js App Router pages
│   │   ├── login/         # Role selector
│   │   ├── dashboard/     # Case search
│   │   ├── case/[caseId]/ # Case detail & chat
│   │   └── admin/         # Admin panel
│   ├── components/        # UI components
│   └── lib/               # API client & utilities
├── scripts/
│   ├── generate_demo_pdfs.py  # Demo PDF generator
│   └── seed_demo.sh           # Full setup script
└── .env.example           # Environment template
```

## 🎭 Demo Roles

| Role | Arabic | Permissions |
|------|--------|-------------|
| Magistrate | قاضي | View cases, Assistant |
| Clerk | كاتب | View cases |
| Admin | مدير النظام | Upload PDFs, Reindex, Manage |

## 📚 Demo Cases

After running `seed_demo.sh`, these cases are available:

| Case ID | Type | Arabic |
|---------|------|--------|
| demo-1001 | Commercial | تجاري |
| demo-1002 | Labor | عمالي |
| demo-1003 | Civil | مدني |
| demo-1004 | Rental Disputes | إيجارات |
| demo-1005 | Criminal | جزائي |
| demo-1006 | Personal Status | أحوال شخصية |

## 🧪 Running Tests

```bash
# Start backend first, then run smoke tests
cd backend
source venv/bin/activate
python tests/smoke.py
```

## 📖 Demo Script - What to Click
