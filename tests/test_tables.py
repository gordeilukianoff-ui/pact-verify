import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pact_verify import Verifier
from pact_verify.api import app
from pact_verify.cli import main

examples = Path(__file__).parent.parent / "examples"
payload = json.loads((examples / "quarterly.json").read_text())
rows = payload["document"]
target = payload["extraction"]
text = "\n".join(" ".join(row) for row in rows)
check = Verifier().check


@pytest.mark.parametrize(
    "source",
    [
        text,
        rows,
        examples / "quarterly.csv",
        text.replace("Item ", "Item|")
        .replace("2025-Q4 ", "2025-Q4|")
        .replace("2026-Q1 ", "2026-Q1|"),
    ],
)
def test_quarter(source):
    r = check(source, target)
    assert r.decision == "accept" and r.issues == ()
    assert r.evidence.calculated_cents == r.evidence.printed_cents == 14389
    assert r.evidence.source_column == 3
    assert r.evidence.source_line == 6


def test_overlapping_issues():
    r = check(text.replace("143.89", "143.88"), target | {"source_column": 2})
    assert r.decision == "review"
    assert r.issues == ("amount_mismatch", "column_mismatch", "arithmetic_mismatch")
    assert r.evidence.calculated_cents - r.evidence.printed_cents == 1


@pytest.mark.parametrize(
    "fields,reason",
    [
        ({"period": "2025-Q4"}, "period_mismatch"),
        ({"period": "2026-Q3"}, "missing_period"),
        ({"period": None}, "invalid_period"),
        ({"net_payable": "117.90"}, "period_mismatch"),
        ({"currency": "USD"}, "currency_mismatch"),
        ({"amount": "143.89"}, "invalid_extraction"),
        ({"net_payable": 143.89}, "invalid_amount"),
        ({"source_line": False}, "line_mismatch"),
        ({"source_column": 3.0}, "column_mismatch"),
        ({"confidence": 0.88}, "invalid_extraction"),
    ],
)
def test_failures(fields, reason):
    assert check(rows, target | fields).reason == reason


@pytest.mark.parametrize(
    "before,after,reason",
    [
        ("2025-Q4", "2026-Q2", "ambiguous_header"),
        ("2025-Q4", "2025-13", "ambiguous_header"),
        ("112.00", "143.89", "indistinguishable_periods"),
        ("EUR", "XXX", "invalid_statement_or_currency"),
        ("0.01", "0.0l", "invalid_cell"),
        ("Gross sales", "Gross", "unrecognized_row"),
        ("Gross sales", "Refunds", "duplicate_row"),
        ("0.01", "0.10", "arithmetic_mismatch"),
    ],
)
def test_mutation(before, after, reason):
    assert check(text.replace(before, after), target).reason == reason


def test_comma():
    source = (
        text.replace("150.00", "1150.00").replace("143.89", "1143.89").replace(".", ",")
    )
    extraction = target | {"net_payable": "1.143,89"}
    assert (
        Verifier(decimal_separator=",").check(source, extraction).decision == "accept"
    )
    assert check(source, extraction).decision == "review"
    with pytest.raises(ValueError):
        Verifier(decimal_separator="auto")


def test_json(tmp_path):
    path = tmp_path / "doc.json"
    path.write_text(json.dumps(rows))
    assert check(path, target).decision == "accept"
    assert check(str(path), target).decision == "review"
    path.write_text("bad")
    assert check(path, target).reason == "file_read_error"
    path.write_text(json.dumps(rows + [["a\nb"]]))
    assert check(path, target).decision == "review"
    assert check(tmp_path / "missing.csv", target).reason == "file_unavailable"


def test_api_and_cli(monkeypatch, capsys):
    api = TestClient(app)
    assert api.post("/check", json=payload).json()["decision"] == "accept"
    assert (
        api.post("/check", json=payload | {"decimal_separator": "x"}).status_code == 422
    )
    assert (
        api.post(
            "/check", json=payload | {"document": str(examples / "quarterly.csv")}
        ).json()["decision"]
        == "review"
    )
    monkeypatch.setattr(sys, "argv", ["pact-verify", str(examples / "quarterly.json")])
    assert main() == 0 and json.loads(capsys.readouterr().out)["decision"] == "accept"


def test_xlsx(tmp_path):
    xlsx = pytest.importorskip("openpyxl")
    book = xlsx.Workbook()
    for row in rows:
        book.active.append(row)
    path = tmp_path / "q.xlsx"
    book.save(path)
    assert check(path, target).decision == "accept"
    book.active["D6"] = "=150-6.10-0.01"
    book.save(path)
    assert check(path, target).reason == "formula_or_error"


def test_pdf(tmp_path):
    pytest.importorskip("pypdf")
    canvas = pytest.importorskip("reportlab.pdfgen.canvas")
    path = tmp_path / "q.pdf"
    pdf = canvas.Canvas(str(path))
    pdf.setFont("Courier", 12)
    for i, line in enumerate(text.splitlines()):
        pdf.drawString(50, 700 - i * 20, line)
    pdf.save()
    assert check(path, target).decision == "accept"


def test_ocr(tmp_path, monkeypatch):
    import subprocess

    image = pytest.importorskip("PIL.Image")
    path = tmp_path / "q.png"
    image.new("RGB", (300, 100)).save(path)

    def fake(cmd, **kw):
        assert cmd[0] == "tesseract" and kw["input"].startswith(b"\x89PNG")
        return subprocess.CompletedProcess(cmd, 0, stdout=text.encode())

    monkeypatch.setattr(subprocess, "run", fake)
    assert check(path, target).decision == "accept"
