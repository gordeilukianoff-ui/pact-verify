"""No inference calls, floats, or OCR repairs. Amounts are integer cents."""

import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from typing import Literal

MONEY = re.compile(
    r"(?:0|[1-9][0-9]{0,11}|[1-9][0-9]{0,2}(?:,[0-9]{3}){1,3})\.[0-9]{2}"
)
LABELS = ("Gross sales", "Total fees", "Refunds", "Net payable")
EXTRA = ("Network fee", "Service fee", "Reserve excl.")
INPUT_LIMIT = 65536


def _cents(s: str) -> int | None:
    if not isinstance(s, str) or not MONEY.fullmatch(s):
        return None
    return int(s.replace(",", "").replace(".", ""))


@dataclass(frozen=True)
class Prediction:
    amount: str
    currency: str
    source_line: int | None = None
    source_column: int | None = None


@dataclass(frozen=True)
class Evidence:
    header_line: int
    source_line: int
    current_column: int
    current_cents: int
    previous_cents: int
    calculated_cents: int


@dataclass(frozen=True)
class Result:
    decision: Literal["accept", "review"]
    reason: str
    evidence: Evidence | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def _review(reason, evidence=None):
    return Result("review", reason, evidence)


def verify(document: str, prediction: Prediction | Mapping[str, object]) -> Result:
    """Validate CURRENT Net payable. Lines and amount columns are one-based."""
    if not isinstance(document, str) or not document or len(document) > INPUT_LIMIT:
        return _review("invalid_document")
    if isinstance(prediction, Mapping):
        try:
            prediction = Prediction(**prediction)
        except TypeError:
            return _review("invalid_prediction")
    if not isinstance(prediction, Prediction):
        return _review("invalid_prediction")
    if prediction.currency != "USD":
        return _review("currency_mismatch")
    amount = _cents(prediction.amount)
    if amount is None:
        return _review("invalid_amount")
    lines = [
        (n, s.strip()) for n, s in enumerate(document.splitlines(), 1) if s.strip()
    ]
    if len(lines) < 2 or not re.fullmatch(
        r"Settlement[ \t]+[A-Za-z0-9_-]+[ \t]+USD", lines[0][1]
    ):
        return _review("invalid_statement_or_currency")

    def fields(s):
        if "|" in s:
            return [x.strip() for x in s.split("|")]
        return s.rsplit(None, 2)

    header = fields(lines[1][1])
    if (
        len(header) != 3
        or header[0] != "Item"
        or set(header[1:]) != {"CURRENT", "PREVIOUS"}
    ):
        return _review("ambiguous_header")
    col = header.index("CURRENT") - 1
    rows = {}
    locations = {}
    for line, s in lines[2:]:
        parts = fields(s)
        if len(parts) != 3:
            return _review("unrecognized_row")
        label = " ".join(parts[0].split())
        if label not in LABELS + EXTRA:
            return _review("unrecognized_row")
        if label in rows:
            return _review("duplicate_row")
        x, y = map(_cents, parts[1:])
        if x is None or y is None:
            return _review("invalid_cell")
        rows[label] = (x, y)
        locations[label] = line
    if any(k not in rows for k in LABELS):
        return _review("missing_row")
    gross, fees, refunds, net = (rows[k] for k in LABELS)
    expected = gross[col] - fees[col] - refunds[col]
    ev = Evidence(
        lines[1][0], locations["Net payable"], col + 1, net[col], net[1 - col], expected
    )
    if net[0] == net[1]:
        return _review("indistinguishable_periods", ev)
    if amount != net[col]:
        return _review(
            "period_mismatch" if amount == net[1 - col] else "amount_mismatch", ev
        )
    for actual, wanted, reason in (
        (prediction.source_line, ev.source_line, "line_mismatch"),
        (prediction.source_column, col + 1, "column_mismatch"),
    ):
        if actual is not None and (type(actual) is not int or actual != wanted):
            return _review(reason, ev)
    if expected != net[col]:
        return _review("arithmetic_mismatch", ev)
    if any(k in rows for k in EXTRA[:2]) and (
        not all(k in rows for k in EXTRA[:2])
        or sum(rows[k][col] for k in EXTRA[:2]) != fees[col]
    ):
        return _review("fee_mismatch", ev)
    return Result("accept", "verified", ev)


def verify_cycle(
    document: str, predictions: Mapping[str, Prediction | Mapping[str, object]]
) -> Result:
    """Check answers for original, header swap, value swap and joint swap.

    Caller supplies the four outputs. This cannot prove the prompts were sent.
    """
    if not isinstance(predictions, Mapping) or set(predictions) != {
        "00",
        "10",
        "01",
        "11",
    }:
        return _review("missing_variant")
    original = verify(document, predictions["00"])
    if original.decision != "accept":
        return original
    ev = original.evidence
    assert ev is not None
    for key in ("10", "01", "11"):
        p = predictions[key]
        if isinstance(p, Mapping):
            try:
                p = Prediction(**p)
            except TypeError:
                return _review("invalid_prediction", ev)
        if not isinstance(p, Prediction) or p.currency != "USD":
            return _review("invalid_prediction", ev)
        expected = ev.current_cents if key == "11" else ev.previous_cents
        if _cents(p.amount) != expected:
            return _review("cycle_mismatch", ev)
        column = 3 - ev.current_column if key[0] == "1" else ev.current_column
        for actual, wanted in (
            (p.source_line, ev.source_line),
            (p.source_column, column),
        ):
            if actual is not None and (type(actual) is not int or actual != wanted):
                return _review("citation_mismatch", ev)
    return original
