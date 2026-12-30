import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from pact_verify import Prediction, verify, verify_cycle
from pact_verify.api import app
from pact_verify.cli import main

example = Path(__file__).parent.parent / "examples" / "statement.json"
data = json.loads(example.read_text())
doc = data["document"]
correct = data["prediction"]
api = TestClient(app)


@pytest.mark.parametrize("amount", ["1034.67", "1,034.67"])
def test_currency(amount):
    r = verify(doc, Prediction(amount, "USD"))
    assert r.decision == "accept"
    assert r.evidence.current_column == 2
    assert r.evidence.calculated_cents == 103467


@pytest.mark.parametrize(
    "change,reason",
    [
        ({"amount": "873.95"}, "period_mismatch"),
        ({"amount": "34.67"}, "amount_mismatch"),
        ({"amount": "1,03,4.67"}, "invalid_amount"),
        ({"amount": 1034.67}, "invalid_amount"),
        ({"amount": "1e3"}, "invalid_amount"),
        ({"amount": "-1034.67"}, "invalid_amount"),
        ({"amount": "1034.670"}, "invalid_amount"),
        ({"currency": "EUR"}, "currency_mismatch"),
        ({"source_line": -1}, "line_mismatch"),
        ({"source_column": 1}, "column_mismatch"),
        ({"source_line": True}, "line_mismatch"),
        ({"confidence": 1}, "invalid_prediction"),
    ],
)
def test_prediction(change, reason):
    assert verify(doc, correct | change).reason == reason


@pytest.mark.parametrize(
    "old,new,reason",
    [
        ("CURRENT", "PREVIOUS", "ambiguous_header"),
        ("USD", "CAD", "invalid_statement_or_currency"),
        ("873.95", "1034.67", "indistinguishable_periods"),
        ("4.61", "4.62", "fee_mismatch"),
        ("23.83", "23.84", "arithmetic_mismatch"),
        ("Refunds", "Other", "unrecognized_row"),
        ("1,034.67", "$034.67", "invalid_cell"),
        ("1,034.67", "1034.67 400.00", "unrecognized_row"),
    ],
)
def test_corruption(old, new, reason):
    assert verify(doc.replace(old, new), correct).reason == reason


def test_rows():
    assert (
        verify(doc + "\nNet payable 873.95 1034.67", correct).reason == "duplicate_row"
    )
    assert verify(doc + "\nReference 1034.67", correct).decision == "review"
    assert verify(doc.split("\nTotal fees")[0], correct).reason == "missing_row"
    assert verify("\n" + doc, correct).reason == "line_mismatch"
    assert (
        verify(doc.replace("PREVIOUS CURRENT", "CURRENT PREVIOUS"), correct).reason
        == "period_mismatch"
    )


def test_cycle():
    a, b = Prediction("1034.67", "USD"), Prediction("873.95", "USD")
    batch = {"00": a, "10": b, "01": b, "11": a}
    assert verify_cycle(doc, batch).decision == "accept"
    assert verify_cycle(doc, dict.fromkeys(batch, a)).reason == "cycle_mismatch"
    assert verify_cycle(doc, dict(zip(batch, [b, a, a, b]))).reason == "period_mismatch"
    assert verify_cycle(doc, {}).decision == "review"
    assert verify_cycle(doc, batch | {"11": correct}).reason == "citation_mismatch"


def test_api():
    assert api.post("/verify", json=data).json() == verify(**data).to_dict()
    assert (
        api.post("/cycle", json={"document": doc, "predictions": {}}).json()["decision"]
        == "review"
    )
    invalid = api.post("/verify", json={"document": doc})
    assert invalid.status_code == 422 and "Settlement" not in invalid.text


def test_cli(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(sys, "argv", ["pact-verify", str(example)])
    assert main() == 0 and json.loads(capsys.readouterr().out)["reason"] == "verified"
    p = tmp_path / "payload.json"
    monkeypatch.setattr(sys, "argv", ["pact-verify", str(p)])
    p.write_text(json.dumps(data | {"prediction": {}}))
    assert main() == 1
    p.write_text("bad")
    assert main() == 2
