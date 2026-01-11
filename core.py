from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path


_ENV_LOADED = False


def load_env_file(dotenv_path: Path | None = None) -> None:
    global _ENV_LOADED
    if _ENV_LOADED:
        return

    candidates: list[Path] = []
    if dotenv_path is not None:
        candidates.append(dotenv_path)
    else:
        candidates.append(Path.cwd() / ".env")
        candidates.append(Path(__file__).resolve().parent / ".env")

    env_path = next((p for p in candidates if p.is_file()), None)
    if not env_path:
        _ENV_LOADED = True
        return

    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not key:
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        os.environ.setdefault(key, value)

    _ENV_LOADED = True


def get_ghostscript_path() -> str | None:
    load_env_file()
    return os.environ.get("GHOSTSCRIPT_PATH")


def get_libreoffice_path() -> str | None:
    load_env_file()
    return os.environ.get("LIBREOFFICE_PATH")


def _normalize_office_engine(engine: str | None) -> str:
    v = (engine or "libreoffice").strip().lower()
    if v in {"libreoffice", "lo"}:
        return "libreoffice"
    if v in {"msoffice", "ms-office", "ms_office", "office"}:
        return "msoffice"
    raise ValueError("engine must be libreoffice or msoffice")


def _require_windows() -> None:
    if os.name != "nt":
        raise RuntimeError("MS Office conversion is only supported on Windows.")


def _import_win32com():
    import importlib

    try:
        win32com = importlib.import_module("win32com.client")
    except Exception as e:
        raise RuntimeError(
            "pywin32 is required for MS Office conversion. Install it with: python -m pip install pywin32"
        ) from e
    return win32com


def _convert_msoffice_word_to_pdf(input_file: Path, output_pdf: Path) -> None:
    _require_windows()
    win32 = _import_win32com()
    ensure_parent_dir(output_pdf)
    if output_pdf.exists():
        output_pdf.unlink()

    try:
        word = win32.DispatchEx("Word.Application")
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(
            "MS Word COM automation failed. Ensure Microsoft Word is installed and registered. "
            "Or choose engine=libreoffice."
        ) from e
    word.Visible = False
    word.DisplayAlerts = 0
    try:
        doc = word.Documents.Open(str(input_file), ReadOnly=True, AddToRecentFiles=False)
        try:
            doc.ExportAsFixedFormat(str(output_pdf), 17)
        finally:
            doc.Close(False)
    finally:
        word.Quit()


def _convert_msoffice_excel_to_pdf(input_file: Path, output_pdf: Path) -> None:
    _require_windows()
    win32 = _import_win32com()
    ensure_parent_dir(output_pdf)
    if output_pdf.exists():
        output_pdf.unlink()

    try:
        excel = win32.DispatchEx("Excel.Application")
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(
            "MS Excel COM automation failed. Ensure Microsoft Excel is installed and registered. "
            "Or choose engine=libreoffice."
        ) from e
    excel.Visible = False
    excel.DisplayAlerts = False
    try:
        wb = excel.Workbooks.Open(str(input_file), ReadOnly=True, AddToMru=False)
        try:
            wb.ExportAsFixedFormat(0, str(output_pdf))
        finally:
            wb.Close(False)
    finally:
        excel.Quit()


def _convert_msoffice_powerpoint_to_pdf(input_file: Path, output_pdf: Path) -> None:
    _require_windows()
    win32 = _import_win32com()
    ensure_parent_dir(output_pdf)
    if output_pdf.exists():
        output_pdf.unlink()

    try:
        powerpoint = win32.DispatchEx("PowerPoint.Application")
    except Exception as e:  # noqa: BLE001
        raise RuntimeError(
            "MS PowerPoint COM automation failed. Ensure Microsoft PowerPoint is installed and registered. "
            "Or choose engine=libreoffice."
        ) from e
    try:
        presentation = powerpoint.Presentations.Open(
            str(input_file),
            ReadOnly=True,
            WithWindow=False,
        )
        try:
            presentation.SaveAs(str(output_pdf), 32)
        finally:
            presentation.Close()
    finally:
        powerpoint.Quit()


def convert_msoffice_to_pdf(input_file: Path, output_pdf: Path, kind: str) -> None:
    resolved_kind = (kind or "").strip().lower()
    if resolved_kind == "word":
        _convert_msoffice_word_to_pdf(input_file, output_pdf)
        return
    if resolved_kind == "excel":
        _convert_msoffice_excel_to_pdf(input_file, output_pdf)
        return
    if resolved_kind == "powerpoint":
        _convert_msoffice_powerpoint_to_pdf(input_file, output_pdf)
        return
    raise ValueError("kind must be word, excel, or powerpoint")


def ensure_parent_dir(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)


def merge_pdfs(inputs: list[Path], output: Path, password: str | None) -> None:
    import pikepdf

    ensure_parent_dir(output)
    out_pdf = pikepdf.Pdf.new()
    for input_path in inputs:
        with pikepdf.Pdf.open(input_path, password=password or "") as src:
            out_pdf.pages.extend(src.pages)
    out_pdf.save(output)


def split_pdf(
    input_pdf: Path,
    output_dir: Path,
    name_template: str,
    password: str | None,
) -> None:
    import pikepdf

    output_dir.mkdir(parents=True, exist_ok=True)
    stem = input_pdf.stem
    with pikepdf.Pdf.open(input_pdf, password=password or "") as pdf:
        total = len(pdf.pages)
        width = len(str(total))
        for idx, page in enumerate(pdf.pages, start=1):
            out = pikepdf.Pdf.new()
            out.pages.append(page)
            filename = name_template.format(stem=stem, page=idx, total=total, width=width)
            out_path = output_dir / filename
            out.save(out_path)


def convert_to_images(
    input_pdf: Path,
    output_dir: Path,
    fmt: str,
    dpi: int,
    password: str | None,
) -> None:
    import fitz

    if fmt.lower() not in {"png", "jpg", "jpeg"}:
        raise ValueError("format must be one of: png, jpg, jpeg")
    fmt = "jpg" if fmt.lower() == "jpeg" else fmt.lower()

    output_dir.mkdir(parents=True, exist_ok=True)
    doc = fitz.open(input_pdf)
    if doc.needs_pass:
        if not password:
            raise RuntimeError("The PDF requires a password. Pass --password.")
        if not doc.authenticate(password):
            raise RuntimeError("Invalid password.")

    scale = dpi / 72.0
    matrix = fitz.Matrix(scale, scale)
    width = len(str(doc.page_count))
    stem = input_pdf.stem
    for page_index in range(doc.page_count):
        page = doc.load_page(page_index)
        pix = page.get_pixmap(matrix=matrix, alpha=False)
        out_name = f"{stem}_p{page_index + 1:0{width}d}.{fmt}"
        pix.save(str(output_dir / out_name))


def _open_fitz_document(input_pdf: Path, password: str | None):
    import fitz

    doc = fitz.open(input_pdf)
    if doc.needs_pass:
        if not password:
            raise RuntimeError("The PDF requires a password. Pass --open-password.")
        if not doc.authenticate(password):
            raise RuntimeError("Invalid password.")
    return doc


def _optimize_pdf_pikepdf(
    input_pdf: Path,
    output_pdf: Path,
    open_password: str | None,
    inplace: bool,
    linearize: bool,
) -> None:
    import pikepdf

    if inplace:
        output_pdf = input_pdf

    ensure_parent_dir(output_pdf)
    with pikepdf.Pdf.open(
        input_pdf,
        password=open_password or "",
        allow_overwriting_input=inplace,
    ) as pdf:
        pdf.remove_unreferenced_resources()
        pdf.save(
            output_pdf,
            compress_streams=True,
            recompress_flate=True,
            object_stream_mode=pikepdf.ObjectStreamMode.generate,
            linearize=linearize,
        )


def _find_ghostscript_executable(explicit_path: str | None) -> str | None:
    if explicit_path:
        p = Path(explicit_path)
        if p.is_file():
            return str(p)
        return None

    for candidate in ("gswin64c", "gswin32c", "gs"):
        found = shutil.which(candidate)
        if found:
            return found
    return None


def _optimize_pdf_ghostscript(
    input_pdf: Path,
    output_pdf: Path,
    gs_path: str | None,
    preset: str,
) -> None:
    gs_exe = _find_ghostscript_executable(gs_path)
    if not gs_exe:
        raise RuntimeError(
            "Ghostscript not found. Install Ghostscript and ensure gswin64c/gs is on PATH, "
            "or pass --gs-path to the executable."
        )

    ensure_parent_dir(output_pdf)
    pdf_settings = f"/{preset}"

    cmd = [
        gs_exe,
        "-sDEVICE=pdfwrite",
        "-dCompatibilityLevel=1.4",
        "-dNOPAUSE",
        "-dBATCH",
        "-dSAFER",
        "-dDetectDuplicateImages=true",
        "-dCompressFonts=true",
        "-dSubsetFonts=true",
        f"-dPDFSETTINGS={pdf_settings}",
        f"-sOutputFile={str(output_pdf)}",
        str(input_pdf),
    ]
    subprocess.run(cmd, check=True)


def _optimize_pdf_rasterize(
    input_pdf: Path,
    output_pdf: Path,
    open_password: str | None,
    dpi: int,
    jpeg_quality: int,
    grayscale: bool,
) -> None:
    import fitz

    if dpi <= 0:
        raise ValueError("dpi must be > 0")
    if not (1 <= jpeg_quality <= 100):
        raise ValueError("jpeg-quality must be between 1 and 100")

    doc = _open_fitz_document(input_pdf, open_password)
    out = fitz.open()

    scale = dpi / 72.0
    matrix = fitz.Matrix(scale, scale)
    colorspace = fitz.csGRAY if grayscale else fitz.csRGB

    for page_index in range(doc.page_count):
        page = doc.load_page(page_index)
        rect = page.rect
        pix = page.get_pixmap(matrix=matrix, alpha=False, colorspace=colorspace)
        img_bytes = pix.tobytes("jpeg", jpg_quality=jpeg_quality)
        out_page = out.new_page(width=rect.width, height=rect.height)
        out_page.insert_image(rect, stream=img_bytes)

    ensure_parent_dir(output_pdf)
    out.save(str(output_pdf), garbage=4, deflate=True, clean=True)


def set_password(
    input_pdf: Path,
    output_pdf: Path,
    user_password: str,
    open_password: str | None,
    inplace: bool,
) -> None:
    import pikepdf

    if inplace:
        output_pdf = input_pdf

    ensure_parent_dir(output_pdf)
    with pikepdf.Pdf.open(
        input_pdf,
        password=open_password or "",
        allow_overwriting_input=inplace,
    ) as pdf:
        encryption = pikepdf.Encryption(
            user=user_password,
            owner=user_password,
        )
        pdf.save(output_pdf, encryption=encryption)


def optimize_pdf(
    input_pdf: Path,
    output_pdf: Path,
    open_password: str | None,
    inplace: bool,
    linearize: bool,
    method: str,
    gs_path: str | None,
    gs_preset: str,
    raster_dpi: int,
    raster_jpeg_quality: int,
    raster_grayscale: bool,
) -> None:
    if method == "pikepdf":
        _optimize_pdf_pikepdf(
            input_pdf=input_pdf,
            output_pdf=output_pdf,
            open_password=open_password,
            inplace=inplace,
            linearize=linearize,
        )
        return

    if inplace:
        raise RuntimeError("--inplace is only supported with --method pikepdf.")

    if method == "gs":
        if open_password:
            raise RuntimeError(
                "Ghostscript optimization does not support encrypted PDFs here. "
                "Decrypt first using the password command."
            )
        _optimize_pdf_ghostscript(
            input_pdf=input_pdf,
            output_pdf=output_pdf,
            gs_path=gs_path or get_ghostscript_path(),
            preset=gs_preset,
        )
        return

    if method == "raster":
        _optimize_pdf_rasterize(
            input_pdf=input_pdf,
            output_pdf=output_pdf,
            open_password=open_password,
            dpi=raster_dpi,
            jpeg_quality=raster_jpeg_quality,
            grayscale=raster_grayscale,
        )
        return

    raise RuntimeError(f"Unknown optimize method: {method}")


def convert_images_to_pdf(inputs: list[Path], output_pdf: Path) -> None:
    import fitz

    if not inputs:
        raise ValueError("At least one image is required.")

    def convert_single_image_to_pdf(input_image: Path, out_pdf: Path) -> None:
        img_doc = fitz.open(str(input_image))
        try:
            pdf_bytes = img_doc.convert_to_pdf()
        finally:
            img_doc.close()

        img_pdf = fitz.open("pdf", pdf_bytes)
        try:
            ensure_parent_dir(out_pdf)
            img_pdf.save(str(out_pdf))
        finally:
            img_pdf.close()

    if len(inputs) == 1:
        convert_single_image_to_pdf(inputs[0], output_pdf)
        return

    with tempfile.TemporaryDirectory(prefix="pdfkit_imgpdf_") as td:
        tmp = Path(td)
        intermediate_pdfs: list[Path] = []
        for idx, input_image in enumerate(inputs, start=1):
            out_name = f"{idx:05d}_{input_image.stem}.pdf"
            out_path = tmp / out_name
            convert_single_image_to_pdf(input_image, out_path)
            intermediate_pdfs.append(out_path)

        merge_pdfs(intermediate_pdfs, output_pdf, password=None)


def convert_image_to_pdf(input_image: Path, output_pdf: Path) -> None:
    convert_images_to_pdf([input_image], output_pdf)


def _find_libreoffice_executable(explicit_path: str | None) -> str | None:
    if explicit_path:
        p = Path(explicit_path)
        if p.is_file():
            return str(p)
        return None

    for candidate in ("soffice", "libreoffice"):
        found = shutil.which(candidate)
        if found:
            return found
    return None


def convert_office_to_pdf(
    input_file: Path,
    output_pdf: Path,
    libreoffice_path: str | None = None,
) -> None:
    exe = _find_libreoffice_executable(libreoffice_path or get_libreoffice_path())
    if not exe:
        raise RuntimeError(
            "LibreOffice not found. Install LibreOffice and ensure 'soffice' is on PATH, "
            "or pass libreoffice_path to the executable."
        )

    with tempfile.TemporaryDirectory(prefix="pdfkit_lo_") as td:
        out_dir = Path(td)
        cmd = [
            exe,
            "--headless",
            "--nologo",
            "--nolockcheck",
            "--nodefault",
            "--nofirststartwizard",
            "--convert-to",
            "pdf",
            "--outdir",
            str(out_dir),
            str(input_file),
        ]

        try:
            result = subprocess.run(
                cmd,
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
            )
        except subprocess.CalledProcessError as e:
            raise RuntimeError(
                "LibreOffice conversion failed."
                + (f"\n\n{e.stdout.strip()}" if getattr(e, "stdout", None) else "")
            ) from e

        expected = out_dir / f"{input_file.stem}.pdf"
        if expected.is_file():
            produced = expected
        else:
            pdfs = sorted(out_dir.glob("*.pdf"))
            if len(pdfs) == 1:
                produced = pdfs[0]
            else:
                out = (result.stdout or "").strip()
                raise RuntimeError(
                    "LibreOffice did not produce a PDF."
                    + (f"\n\n{out}" if out else "")
                )

        ensure_parent_dir(output_pdf)
        shutil.copyfile(produced, output_pdf)


def convert_word_to_pdf(
    input_file: Path,
    output_pdf: Path,
    libreoffice_path: str | None = None,
    engine: str | None = None,
) -> None:
    resolved_engine = _normalize_office_engine(engine)
    if resolved_engine == "msoffice":
        convert_msoffice_to_pdf(input_file, output_pdf, kind="word")
        return
    convert_office_to_pdf(input_file, output_pdf, libreoffice_path=libreoffice_path)


def convert_excel_to_pdf(
    input_file: Path,
    output_pdf: Path,
    libreoffice_path: str | None = None,
    engine: str | None = None,
) -> None:
    resolved_engine = _normalize_office_engine(engine)
    if resolved_engine == "msoffice":
        convert_msoffice_to_pdf(input_file, output_pdf, kind="excel")
        return
    convert_office_to_pdf(input_file, output_pdf, libreoffice_path=libreoffice_path)


def convert_powerpoint_to_pdf(
    input_file: Path,
    output_pdf: Path,
    libreoffice_path: str | None = None,
    engine: str | None = None,
) -> None:
    resolved_engine = _normalize_office_engine(engine)
    if resolved_engine == "msoffice":
        convert_msoffice_to_pdf(input_file, output_pdf, kind="powerpoint")
        return
    convert_office_to_pdf(input_file, output_pdf, libreoffice_path=libreoffice_path)
