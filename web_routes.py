from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Callable, TypeVar

from core import (
    convert_excel_to_pdf,
    convert_images_to_pdf,
    convert_powerpoint_to_pdf,
    convert_to_images,
    convert_word_to_pdf,
    merge_pdfs,
    optimize_pdf,
    set_password,
    split_pdf,
)
from web_helpers import infer_office_kind, safe_filename, save_upload_to_temp_dir, temp_workdir, zip_dir_to_bytes

if TYPE_CHECKING:
    from flask import Blueprint, Response
    from werkzeug.datastructures import FileStorage

T = TypeVar("T")


def create_ui_blueprint(error_page: Callable[[str], "Response"]) -> "Blueprint":
    from flask import Blueprint, Response, current_app, render_template, request

    def require_files(field: str, multiple: bool) -> list["FileStorage"]:
        if multiple:
            files = request.files.getlist(field)
            if not files or all(not f or not f.filename for f in files):
                raise ValueError("No files uploaded.")
            return files
        f = request.files.get(field)
        if not f or not f.filename:
            raise ValueError("No file uploaded.")
        return [f]

    def handle_exceptions(fn: Callable[..., T]) -> Callable[..., T | Response]:
        def _wrapped(*args, **kwargs):  # type: ignore[no-untyped-def]
            try:
                return fn(*args, **kwargs)
            except Exception as e:  # noqa: BLE001
                name = getattr(fn, "__name__", "handler")
                if isinstance(e, ValueError):
                    current_app.logger.info("Request rejected: %s: %s", name, str(e))
                else:
                    current_app.logger.exception("Request failed: %s", name)
                return error_page(str(e))

        _wrapped.__name__ = getattr(fn, "__name__", "handler")
        return _wrapped

    bp = Blueprint("ui", __name__)

    @bp.get("/", endpoint="home")
    @handle_exceptions
    def home() -> str:
        return render_template("index.html", title="PDF Kit")

    @bp.get("/merge", endpoint="merge_form")
    @handle_exceptions
    def merge_form() -> str:
        return render_template("merge.html", title="Merge")

    @bp.post("/merge", endpoint="merge_run")
    @handle_exceptions
    def merge_run():
        uploads = require_files("files", multiple=True)
        password = (request.form.get("password") or "").strip() or None
        output_name = safe_filename(request.form.get("output_name") or "merged.pdf")
        if not output_name.lower().endswith(".pdf"):
            output_name += ".pdf"

        with temp_workdir(prefix="pdftool_web_") as tmp:
            in_paths: list[Path] = []
            for f in uploads:
                name = safe_filename(f.filename or "")
                if not name.lower().endswith(".pdf"):
                    name += ".pdf"
                dst = tmp / name
                f.save(dst)
                in_paths.append(dst)

            out_path = tmp / output_name
            merge_pdfs(in_paths, out_path, password)
            data = out_path.read_bytes()

        return Response(
            data,
            mimetype="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{output_name}"'},
        )

    @bp.get("/split", endpoint="split_form")
    @handle_exceptions
    def split_form() -> str:
        return render_template("split.html", title="Split")

    @bp.post("/split", endpoint="split_run")
    @handle_exceptions
    def split_run():
        upload = require_files("file", multiple=False)[0]
        password = (request.form.get("password") or "").strip() or None
        name_template = (request.form.get("name_template") or "{stem}_p{page:0{width}d}.pdf").strip()

        with temp_workdir(prefix="pdftool_web_") as tmp:
            input_name = safe_filename(upload.filename or "")
            if not input_name.lower().endswith(".pdf"):
                input_name += ".pdf"
            input_path = tmp / input_name
            upload.save(input_path)

            out_dir = tmp / "pages"
            split_pdf(input_path, out_dir, name_template, password)
            zip_bytes = zip_dir_to_bytes(out_dir)

        zip_name = f"{Path(input_name).stem}_pages.zip"
        return Response(
            zip_bytes,
            mimetype="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{zip_name}"'},
        )

    @bp.get("/render-pages-to-images", endpoint="render_pages_to_images_form")
    @handle_exceptions
    def render_pages_to_images_form() -> str:
        return render_template("render_pages_to_images.html", title="Render Pages to Images")

    @bp.post("/render-pages-to-images", endpoint="render_pages_to_images_run")
    @handle_exceptions
    def render_pages_to_images_run():
        upload = require_files("file", multiple=False)[0]
        password = (request.form.get("password") or "").strip() or None
        fmt = (request.form.get("format") or "png").strip()
        dpi = int(request.form.get("dpi") or "200")

        with temp_workdir(prefix="pdftool_web_") as tmp:
            input_name = safe_filename(upload.filename or "")
            if not input_name.lower().endswith(".pdf"):
                input_name += ".pdf"
            input_path = tmp / input_name
            upload.save(input_path)

            out_dir = tmp / "images"
            convert_to_images(input_path, out_dir, fmt, dpi, password)
            zip_bytes = zip_dir_to_bytes(out_dir)

        zip_name = f"{Path(input_name).stem}_images.zip"
        return Response(
            zip_bytes,
            mimetype="application/zip",
            headers={"Content-Disposition": f'attachment; filename="{zip_name}"'},
        )

    @bp.get("/convert-images-to-pdf", endpoint="convert_images_to_pdf_form")
    @handle_exceptions
    def convert_images_to_pdf_form() -> str:
        return render_template("convert_images_to_pdf.html", title="Images → PDF")

    @bp.post("/convert-images-to-pdf", endpoint="convert_images_to_pdf_run")
    @handle_exceptions
    def convert_images_to_pdf_run():
        uploads = require_files("files", multiple=True)
        output_name = safe_filename(request.form.get("output_name") or "images.pdf")
        if not output_name.lower().endswith(".pdf"):
            output_name += ".pdf"

        with temp_workdir(prefix="pdftool_web_") as tmp:
            in_paths: list[Path] = []
            for f in uploads:
                name = safe_filename(f.filename or "")
                ext = Path(name).suffix.lower()
                if ext not in {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".gif", ".webp"}:
                    raise ValueError("Images → PDF supports only image files.")
                in_paths.append(save_upload_to_temp_dir(f, tmp))

            out_path = tmp / output_name
            convert_images_to_pdf(in_paths, out_path)
            data = out_path.read_bytes()

        return Response(
            data,
            mimetype="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{output_name}"'},
        )

    @bp.get("/convert-office-to-pdf", endpoint="convert_office_to_pdf_form")
    @handle_exceptions
    def convert_office_to_pdf_form() -> str:
        return render_template("convert_office_to_pdf.html", title="Office → PDF")

    @bp.post("/convert-office-to-pdf", endpoint="convert_office_to_pdf_run")
    @handle_exceptions
    def convert_office_to_pdf_run():
        upload = require_files("file", multiple=False)[0]
        kind = (request.form.get("kind") or "auto").strip().lower()
        engine = (request.form.get("engine") or "libreoffice").strip().lower()
        output_name = safe_filename(request.form.get("output_name") or "output.pdf")
        if not output_name.lower().endswith(".pdf"):
            output_name += ".pdf"

        with temp_workdir(prefix="pdftool_web_") as tmp:
            input_path = save_upload_to_temp_dir(upload, tmp)

            resolved_kind = kind
            if resolved_kind == "auto":
                resolved_kind = infer_office_kind(input_path.suffix)
            if resolved_kind not in {"word", "excel", "powerpoint"}:
                raise ValueError("Invalid type.")

            out_path = tmp / output_name
            if resolved_kind == "word":
                convert_word_to_pdf(input_path, out_path, engine=engine)
            elif resolved_kind == "excel":
                convert_excel_to_pdf(input_path, out_path, engine=engine)
            else:
                convert_powerpoint_to_pdf(input_path, out_path, engine=engine)

            data = out_path.read_bytes()

        return Response(
            data,
            mimetype="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{output_name}"'},
        )

    @bp.get("/set-password", endpoint="password_form")
    @handle_exceptions
    def password_form() -> str:
        return render_template("password.html", title="Set Password")

    @bp.post("/set-password", endpoint="password_run")
    @handle_exceptions
    def password_run():
        upload = require_files("file", multiple=False)[0]
        user_pass = (request.form.get("user_pass") or "").strip()
        if not user_pass:
            raise ValueError("User password is required.")
        open_password = (request.form.get("open_password") or "").strip() or None

        output_name = safe_filename(request.form.get("output_name") or "encrypted.pdf")
        if not output_name.lower().endswith(".pdf"):
            output_name += ".pdf"

        with temp_workdir(prefix="pdftool_web_") as tmp:
            input_name = safe_filename(upload.filename or "")
            if not input_name.lower().endswith(".pdf"):
                input_name += ".pdf"
            input_path = tmp / input_name
            upload.save(input_path)

            out_path = tmp / output_name
            set_password(
                input_pdf=input_path,
                output_pdf=out_path,
                user_password=user_pass,
                open_password=open_password,
                inplace=False,
            )
            data = out_path.read_bytes()

        return Response(
            data,
            mimetype="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{output_name}"'},
        )

    @bp.get("/optimize", endpoint="optimize_form")
    @handle_exceptions
    def optimize_form() -> str:
        return render_template("optimize.html", title="Optimize PDF")

    @bp.post("/optimize", endpoint="optimize_run")
    @handle_exceptions
    def optimize_run():
        upload = require_files("file", multiple=False)[0]
        method = (request.form.get("method") or "pikepdf").strip()
        open_password = (request.form.get("open_password") or "").strip() or None
        linearize = (request.form.get("linearize") or "no").strip().lower() == "yes"
        gs_preset = (request.form.get("gs_preset") or "ebook").strip()
        raster_dpi = int(request.form.get("raster_dpi") or "150")
        raster_jpeg_quality = int(request.form.get("raster_jpeg_quality") or "75")
        raster_grayscale = (request.form.get("raster_grayscale") or "no").strip().lower() == "yes"

        output_name = safe_filename(request.form.get("output_name") or "optimized.pdf")
        if not output_name.lower().endswith(".pdf"):
            output_name += ".pdf"

        with temp_workdir(prefix="pdftool_web_") as tmp:
            input_name = safe_filename(upload.filename or "")
            if not input_name.lower().endswith(".pdf"):
                input_name += ".pdf"
            input_path = tmp / input_name
            upload.save(input_path)

            out_path = tmp / output_name
            optimize_pdf(
                input_pdf=input_path,
                output_pdf=out_path,
                open_password=open_password,
                inplace=False,
                linearize=linearize,
                method=method,
                gs_path=None,
                gs_preset=gs_preset,
                raster_dpi=raster_dpi,
                raster_jpeg_quality=raster_jpeg_quality,
                raster_grayscale=raster_grayscale,
            )
            data = out_path.read_bytes()

        return Response(
            data,
            mimetype="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{output_name}"'},
        )

    return bp
