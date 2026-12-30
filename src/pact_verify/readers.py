"""Local-file adapters. Remote interfaces only accept text or rows."""

import csv
import io
import json
import subprocess
from pathlib import Path
from zipfile import ZipFile


class ReadError(ValueError):
    """A stable failure code, without file names or source content."""


MAX_BYTES = 8 * 1024 * 1024


def _xlsx(data):
    import openpyxl

    with ZipFile(io.BytesIO(data)) as archive:
        if sum(item.file_size for item in archive.infolist()) > 32 * 1024 * 1024:
            raise ReadError("file_too_large")
    workbook = openpyxl.load_workbook(
        io.BytesIO(data), read_only=True, data_only=False, keep_links=False
    )
    try:
        if len(workbook.sheetnames) != 1:
            raise ReadError("multiple_sheets")
        sheet = workbook.worksheets[0]
        if sheet.sheet_state != "visible":
            raise ReadError("hidden_sheet")
        # Ignore producer-supplied dimensions; inspect actual rows.
        sheet.reset_dimensions()
        rows = []
        for cells in sheet.iter_rows():
            if len(cells) > 25 or len(rows) >= 512:
                raise ReadError("table_too_large")
            if any(c.data_type in ("f", "e") for c in cells):
                raise ReadError("formula_or_error")
            row = ["" if c.value is None else c.value for c in cells]
            while row and row[-1] == "":
                row.pop()
            rows.append(row)
        return rows
    finally:
        workbook.close()


def _pdf(data):
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data), strict=True)
    if reader.is_encrypted or len(reader.pages) != 1:
        raise ReadError("unsupported_pdf")
    text = reader.pages[0].extract_text(extraction_mode="layout")
    if not text.strip():
        raise ReadError("no_text_layer")
    return text


def _ocr(data):
    from PIL import Image

    with Image.open(io.BytesIO(data), formats=["PNG", "JPEG"]) as image:
        if image.width * image.height > 12_000_000 or image.n_frames != 1:
            raise ReadError("unsupported_image")
        buf = io.BytesIO()
        image.convert("RGB").save(buf, format="PNG")
    try:
        run = subprocess.run(
            ["tesseract", "stdin", "stdout", "-l", "eng", "--psm", "6"],
            input=buf.getvalue(),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=30,
            check=True,
        )
    except FileNotFoundError:
        raise ReadError("missing_tesseract") from None
    except subprocess.SubprocessError:
        raise ReadError("ocr_failed") from None
    return run.stdout.decode("utf-8")


def read_file(path: Path):
    if not path.is_file():
        raise ReadError("file_unavailable")
    with path.open("rb") as src:
        data = src.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ReadError("file_too_large")
    ext = path.suffix.lower()
    if ext == ".pdf":
        return _pdf(data)
    if ext == ".xlsx":
        return _xlsx(data)
    if ext in {".png", ".jpg", ".jpeg"}:
        return _ocr(data)
    if ext in {".json", ".txt", ".csv"}:
        text = data.decode("utf-8-sig")
        if ext == ".json":
            return json.loads(text)
        if ext == ".csv":
            return list(csv.reader(io.StringIO(text, newline=""), strict=True))
        return text
    raise ReadError("unsupported_format")
