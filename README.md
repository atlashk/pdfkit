# PDF Kit

A PDF toolbox — merge, split, convert, protect, and optimize PDFs. Single
monorepo with two apps:

```
pdfkit/
├── backend/    FastAPI  (async PDF processing API, in-process worker pool)
└── frontend/   Next.js + TypeScript + Tailwind + shadcn/ui  (web UI)
```

## Architecture

```
Browser ──▶ frontend (Next.js)
                │  POST /api/<op>  ──▶  backend API (FastAPI)  ──▶ saves upload to storage
                │                                                └─▶ submits job to worker pool
                │  GET /api/jobs/{id}         ◀── job state (in-memory registry)
                │  GET /api/jobs/{id}/result  ◀── finished file
                ▼
        ProcessPoolExecutor ──▶ processes PDF ──▶ writes result to storage
```

## Quick start

Start everything (API + frontend) with one command from the repo root:

```bash
docker compose up --build
# Frontend: http://localhost:3000
# API:      http://localhost:8000  (docs: /docs)
```

### Local development (without Docker)

**Backend** — a single API process (jobs run in an in-process worker pool):

```bash
cd backend
python -m venv .venv && . .venv/Scripts/activate   # Windows
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

**Frontend**:

```bash
cd frontend
npm install
cp .env.example .env.local     # NEXT_PUBLIC_API_BASE_URL -> backend URL
npm run dev                     # http://localhost:3000
```

See [`backend/README.md`](backend/README.md) and
[`frontend/README.md`](frontend/README.md) for details.

## Tech stack

| Layer     | Stack |
|-----------|-------|
| Frontend  | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS v4, shadcn/ui |
| Backend   | FastAPI, pydantic-settings |
| Processing| pikepdf, PyMuPDF, LibreOffice, Ghostscript |
| Storage   | filesystem (default) or S3/MinIO — pluggable |
