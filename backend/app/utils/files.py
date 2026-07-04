from __future__ import annotations

import zipfile
from io import BytesIO
from pathlib import Path

# Image extensions accepted by the "images -> PDF" operation.
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".gif", ".webp"}


def safe_filename(name: str) -> str:
    """Convert a user-supplied filename into a filesystem-safe filename."""
    keep = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.")
    cleaned = "".join(ch if ch in keep else "_" for ch in (name or "file"))
    cleaned = cleaned.strip("._")
    return cleaned or "file"


def ensure_pdf_suffix(name: str) -> str:
    """Ensure a filename ends with a ``.pdf`` extension."""
    return name if name.lower().endswith(".pdf") else name + ".pdf"


def resolve_pdf_output_name(raw: str | None, default: str) -> str:
    """Sanitize a user-supplied output name and guarantee a ``.pdf`` suffix."""
    return ensure_pdf_suffix(safe_filename(raw or default))


def infer_office_kind(ext: str) -> str:
    """Infer Office conversion kind (word/excel/powerpoint) from a file extension."""
    ext_l = ext.lower()
    if ext_l in {".doc", ".docx", ".odt", ".rtf"}:
        return "word"
    if ext_l in {".xls", ".xlsx", ".ods", ".csv"}:
        return "excel"
    if ext_l in {".ppt", ".pptx", ".odp"}:
        return "powerpoint"
    raise ValueError("Unsupported Office file type.")


def zip_dir_to_bytes(directory: Path) -> bytes:
    """Return a ZIP archive (bytes) for all files under ``directory``."""
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(directory.rglob("*")):
            if path.is_file():
                zf.write(path, arcname=str(path.relative_to(directory)))
    return buf.getvalue()


def unique_path(directory: Path, name: str) -> Path:
    """Return a path in ``directory`` for ``name``, adding a numeric suffix on collision."""
    dst = directory / name
    if not dst.exists():
        return dst
    stem = dst.stem or "file"
    suffix = dst.suffix
    i = 2
    while True:
        candidate = directory / f"{stem}_{i}{suffix}"
        if not candidate.exists():
            return candidate
        i += 1
