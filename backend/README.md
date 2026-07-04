# PDF Kit — Backend (FastAPI)

Async PDF toolbox API. The HTTP layer accepts uploads and submits work to an
in-process worker pool (`ProcessPoolExecutor`), which performs the actual PDF
processing and writes results to a pluggable object store. Clients submit a
job, poll its status, then download the finished file.

## Stack

- **FastAPI** — HTTP API (`app/main.py`)
- **In-process job runner** — `ProcessPoolExecutor` + in-memory job registry
  (`app/core/jobs.py`); no broker or separate worker process
- **Storage abstraction** — `filesystem` (default) or `s3`/MinIO (`app/infrastructure/storage/`)
- **`app/domain/pdf.py`** — framework-agnostic PDF logic (pikepdf, PyMuPDF, LibreOffice, Ghostscript)

## Job flow

```
POST /api/<operation>  ── save upload to storage ── submit to pool ─▶ 202 { job_id }
GET  /api/jobs/{id}         ─▶ { state: pending | processing | done | error }
GET  /api/jobs/{id}/result  ─▶ streams the finished PDF/ZIP (attachment)
```

Job state is derived from the job's `Future`; the result payload holds the
stored file's key, filename, and media type. State lives in memory: restarting
the server forgets jobs (unknown ids return 404), and finished entries expire
after `PDFKIT_RESULT_TTL_SECONDS`.

## Operations

| Endpoint                          | Input        | Output |
|-----------------------------------|--------------|--------|
| `POST /api/merge`                 | PDFs         | PDF    |
| `POST /api/split`                 | PDF          | ZIP    |
| `POST /api/render-pages-to-images`| PDF          | ZIP    |
| `POST /api/convert-images-to-pdf` | images       | PDF    |
| `POST /api/convert-office-to-pdf` | Office doc   | PDF    |
| `POST /api/set-password`          | PDF          | PDF    |
| `POST /api/optimize`              | PDF          | PDF    |

## Run with Docker (recommended)

The `docker-compose.yml` lives at the **repo root** and starts the whole stack
(API + frontend):

```bash
cd ..            # repo root
docker compose up --build
# API: http://localhost:8000  (docs at /docs)
```

## Run locally

```bash
python -m venv .venv && . .venv/Scripts/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

uvicorn app.main:app --reload --port 8000
```

That's it — jobs run inside the API process.

## Configuration

Environment variables (prefix `PDFKIT_`); see `.env.example`.

| Variable                     | Default                    | Notes |
|------------------------------|----------------------------|-------|
| `PDFKIT_JOB_WORKERS`         | `2`                        | worker pool size (max concurrent jobs) |
| `PDFKIT_RESULT_TTL_SECONDS`  | `3600`                     | how long finished job state is kept |
| `PDFKIT_STORAGE_BACKEND`     | `filesystem`               | or `s3` |
| `PDFKIT_STORAGE_ROOT`        | `/data/storage`            | filesystem backend root |
| `PDFKIT_MAX_UPLOAD_MB`       | `100`                      | upload size limit |
| `PDFKIT_CORS_ORIGINS`        | `["http://localhost:3000"]`| allowed frontend origins |
| `PDFKIT_S3_*`                | —                          | MinIO/S3 settings when `STORAGE_BACKEND=s3` |
| `PDFKIT_LIBREOFFICE_PATH`    | auto-detect                | Office → PDF |
| `PDFKIT_GHOSTSCRIPT_PATH`    | auto-detect                | optimize (`method=gs`) |

## Tests

```bash
pytest        # runs the full job flow with jobs executed inline (PDFKIT_JOBS_EAGER=1)
```

## Layout (layered architecture)

```
app/
├── main.py                     composition root: app factory, middleware, error handlers
│
├── api/                        ── presentation layer (thin HTTP adapters)
│   ├── deps.py                 dependencies (service provider, upload adapters)
│   ├── router.py               router aggregation
│   └── routes/
│       ├── operations.py       7 operation endpoints
│       └── jobs.py             job status / result endpoints
│
├── services/                   ── application layer (orchestration + business rules)
│   ├── job_service.py          submit / status / result; framework-agnostic
│   └── errors.py               JobNotFound / JobNotReady / JobFailed
│
├── domain/                     ── domain layer (pure)
│   └── pdf.py                  PDF operations (pikepdf, PyMuPDF, LibreOffice, Ghostscript)
│
├── infrastructure/             ── infrastructure layer
│   ├── storage/                Storage abstraction (base, filesystem, s3)
│   └── tasks/
│       └── pdf_tasks.py        job functions bridging storage + domain
│
├── core/                       ── cross-cutting config
│   ├── config.py               settings
│   └── jobs.py                 in-process job runner (ProcessPoolExecutor + registry)
│
├── schemas/                    ── DTOs (job models)
└── utils/                      ── filename / zip helpers
```

Dependency direction: `api → services → {domain, infrastructure} → core`.
The domain layer has no dependency on the web framework or the job runner.
