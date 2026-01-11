from __future__ import annotations

import tempfile
import zipfile
from contextlib import contextmanager
from io import BytesIO
from pathlib import Path
from typing import TYPE_CHECKING, Iterator

if TYPE_CHECKING:
    from werkzeug.datastructures import FileStorage


def safe_filename(name: str) -> str:
    """Convert a user-supplied filename into a filesystem-safe filename."""
    keep = set("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_.")
    cleaned = "".join(ch if ch in keep else "_" for ch in (name or "file"))
    cleaned = cleaned.strip("._")
    return cleaned or "file"


def zip_dir_to_bytes(directory: Path) -> bytes:
    """Return a ZIP archive (bytes) for all files under directory."""
    buf = BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(directory.rglob("*")):
            if path.is_file():
                zf.write(path, arcname=str(path.relative_to(directory)))
    return buf.getvalue()


def save_upload_to_temp_dir(upload: "FileStorage", tmp: Path) -> Path:
    """Save an uploaded file into tmp directory without overwriting existing files."""
    name = safe_filename(upload.filename or "")
    dst = tmp / name
    if dst.exists():
        stem = dst.stem or "file"
        suffix = dst.suffix
        i = 2
        while True:
            candidate = tmp / f"{stem}_{i}{suffix}"
            if not candidate.exists():
                dst = candidate
                break
            i += 1
    upload.save(dst)
    return dst


def infer_office_kind(ext: str) -> str:
    """Infer Office conversion kind from file extension."""
    ext_l = ext.lower()
    if ext_l in {".doc", ".docx", ".odt", ".rtf"}:
        return "word"
    if ext_l in {".xls", ".xlsx", ".ods", ".csv"}:
        return "excel"
    if ext_l in {".ppt", ".pptx", ".odp"}:
        return "powerpoint"
    raise ValueError("Unsupported Office file type.")


@contextmanager
def temp_workdir(prefix: str) -> Iterator[Path]:
    """Create and yield a temporary working directory Path."""
    with tempfile.TemporaryDirectory(prefix=prefix) as td:
        yield Path(td)

