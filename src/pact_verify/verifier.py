"""Reconcile one named period in a settlement table, without repairing the source."""

import re
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal

from .core import EXTRA, INPUT_LIMIT, LABELS, _cents
from .readers import ReadError, read_file

CURRENCIES = frozenset(
    [
        "USD",
        "EUR",
        "GBP",
        "CAD",
        "AUD",
        "CHF",
        "NZD",
        "BRL",
        "MXN",
        "INR",
        "CNY",
        "SGD",
        "HKD",
        "PLN",
        "THB",
        "RUB",
        "PAB",
    ]
)
PERIOD = re.compile(r"CURRENT|PREVIOUS|[0-9]{4}(?:-(?:0[1-9]|1[0-2]|Q[1-4]))?")


@dataclass(frozen=True)
class CheckEvidence:
    header_line: int
    source_line: int
    source_column: int
    period: str
    currency: str
    extracted_cents: int
    printed_cents: int
    calculated_cents: int


@dataclass(frozen=True)
class Report:
    decision: Literal["accept", "review"]
    reason: str
    issues: tuple[str, ...]
    evidence: CheckEvidence | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def _fail(reason: str) -> Report:
    return Report("review", reason, (reason,))


def _lines(document):
    if isinstance(document, str):
        if len(document) > INPUT_LIMIT:
            raise ReadError("invalid_document")
        return [
            (i, s.strip()) for i, s in enumerate(document.splitlines(), 1) if s.strip()
        ]
    if not isinstance(document, list) or len(document) > 512:
        raise ReadError("invalid_document")
    out = []
    size = 0
    for i, row in enumerate(document, 1):
        if not isinstance(row, list) or len(row) > 25:
            raise ReadError("invalid_row")
        if not row:
            continue
        for cell in row:
            if (
                not isinstance(cell, str)
                or len(cell.splitlines()) != 1
                or cell.endswith(("\r", "\n"))
            ):
                raise ReadError("invalid_cell")
            size += len(cell)
            if size > INPUT_LIMIT:
                raise ReadError("invalid_document")
        out.append((i, [c.strip() for c in row]))
    return out


def _parts(row, n=None):
    if isinstance(row, list):
        return row
    if "|" in row:
        return [s.strip() for s in row.split("|")]
    return row.rsplit(None, n) if n is not None else row.split()


class Verifier:
    """Validate a table against an explicitly named period, defaulting to CURRENT."""

    def __init__(self, *, decimal_separator: str = "."):
        if decimal_separator not in (".", ","):
            raise ValueError("Specify either '.' or ','")
        self.decimal_separator = decimal_separator

    def _money(self, value):
        if self.decimal_separator == "," and isinstance(value, str):
            value = value.translate(str.maketrans(",.", ".,"))
        return _cents(value)

    def check(
        self, document: str | list[list[str]] | Path, extraction: Mapping[str, object]
    ) -> Report:
        if isinstance(document, Path):
            try:
                document = read_file(document)
            except ReadError as err:
                return _fail(str(err))
            except ImportError:
                return _fail("missing_file_dependency")
            except Exception:  # noqa: BLE001
                # Third-party readers can expose document contents in exception messages.
                return _fail("file_read_error")
        try:
            lines = _lines(document)
        except ReadError as err:
            return _fail(str(err))
        if len(lines) < 2:
            return _fail("invalid_document")
        if (
            not isinstance(extraction, Mapping)
            or set(extraction)
            - {
                "amount",
                "net_payable",
                "period",
                "currency",
                "source_line",
                "source_column",
            }
            or ("amount" in extraction) == ("net_payable" in extraction)
        ):
            return _fail("invalid_extraction")
        amount = self._money(extraction.get("amount", extraction.get("net_payable")))
        if amount is None:
            return _fail("invalid_amount")
        title = _parts(lines[0][1])
        if (
            len(title) != 3
            or title[0] != "Settlement"
            or not re.fullmatch(r"[A-Za-z0-9_-]+", title[1])
            or title[2] not in CURRENCIES
        ):
            return _fail("invalid_statement_or_currency")
        currency = title[2]
        if extraction.get("currency") != currency:
            return _fail("currency_mismatch")
        period = extraction.get("period", "CURRENT")
        if not isinstance(period, str) or not period.isascii():
            return _fail("invalid_period")
        period = period.upper()
        header = _parts(lines[1][1])
        periods = header[1:]
        if (
            not 2 <= len(periods) <= 24
            or header[0] != "Item"
            or len(set(periods)) != len(periods)
            or not all(PERIOD.fullmatch(p) for p in periods)
        ):
            return _fail("ambiguous_header")
        if period not in periods:
            return _fail("missing_period")
        col = periods.index(period)
        rows = {}
        locations = {}
        for line, row in lines[2:]:
            parts = _parts(row, len(periods))
            if len(parts) != len(header):
                return _fail("invalid_row")
            label = " ".join(parts[0].split())
            if label not in LABELS + EXTRA:
                return _fail("unrecognized_row")
            if label in rows:
                return _fail("duplicate_row")
            values = [self._money(x) for x in parts[1:]]
            if None in values:
                return _fail("invalid_cell")
            rows[label] = values
            locations[label] = line
        if not all(label in rows for label in LABELS):
            return _fail("missing_row")
        gross, fees, refunds, net = (rows[label][col] for label in LABELS)
        calculated = gross - fees - refunds
        ev = CheckEvidence(
            lines[1][0],
            locations["Net payable"],
            col + 1,
            period,
            currency,
            amount,
            net,
            calculated,
        )
        issues = []
        nets = rows["Net payable"]
        if nets.count(net) > 1:
            issues.append("indistinguishable_periods")
        if net != amount:
            issues.append("period_mismatch" if amount in nets else "amount_mismatch")
        for field, target, code in (
            ("source_column", col + 1, "column_mismatch"),
            ("source_line", ev.source_line, "line_mismatch"),
        ):
            if field in extraction and (
                type(extraction[field]) is not int or extraction[field] != target
            ):
                issues.append(code)
        if calculated != net:
            issues.append("arithmetic_mismatch")
        if any(k in rows for k in EXTRA[:2]) and (
            not all(k in rows for k in EXTRA[:2])
            or sum(rows[k][col] for k in EXTRA[:2]) != fees
        ):
            issues.append("fee_mismatch")
        if issues:
            return Report("review", issues[0], tuple(issues), ev)
        return Report("accept", "verified", (), ev)
