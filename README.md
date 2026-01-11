# pdfkit

A small PDF utility for common PDF operations.

**Features**
- Merge PDFs
- Split PDFs (one page per file)
- Convert images / Office files to PDF
- Render PDF pages to images (one image per page)
- Set a password (encrypt)
- Optimize output size (re-save/compress)

## Requirements

- Python 3.10+

## Quick Start

Install dependencies:

```bash
python -m pip install -r requirements.txt
```

Start the Web UI:

```bash
python pdfkit.py
```

Then open:

- http://127.0.0.1:8080/

## Docker

Build and run with Docker Compose:

```bash
docker compose up --build
```

Then open:

- http://127.0.0.1:8080/

Or build and run directly:

```bash
docker build -t pdfkit:local .
docker run --rm -p 8080:8080 pdfkit:local
```

Notes:

- The container sets `PDFKIT_HOST=0.0.0.0` so the port is reachable from your machine.
- The image includes LibreOffice and Ghostscript, so Office conversion (LibreOffice engine) and Ghostscript optimization work without configuring paths.
- MS Office conversion (`engine=msoffice`) is Windows-only and won’t work in the Linux container.

## Configuration

Create a `.env` file in the project root to configure optional tool paths:

```env
GHOSTSCRIPT_PATH=C:\Program Files\gs\gs10.03.1\bin\gswin64c.exe
LIBREOFFICE_PATH=C:\Program Files\LibreOffice\program\soffice.exe
```

Web UI settings (can be placed in `.env` too):

- `PDFKIT_HOST` (default: `127.0.0.1`)
- `PDFKIT_PORT` (default: `8080`)
- `PDFKIT_DEBUG` (default: `false`)
- `PDFKIT_MAX_MB` (default: `100`)
