# PACT Verify

**Latest study** · [When Four Models Agree and All Four Are Wrong](https://doi.org/10.5281/zenodo.25819889) (100,000 responses, 5,000 synthetic statements).

[Interactive demo](https://huggingface.co/spaces/gordeilukianoff-ui/PACTBench) · [PACTBench](https://github.com/gordeilukianoff-ui/pactbench) · [Recorded data](https://huggingface.co/datasets/gordeilukianoff-ui/pactbench-600)

A Python library for checking a proposed payout against a settlement with 2–24 named periods. The same checks run from the command line and a local HTTP service. The core uses the standard library and never sends documents to an inference service.

In the [example](https://github.com/gordeilukianoff-ui/pact-verify/blob/main/examples/statement.json), both columns reconcile. Copying the previous net instead of the current one would understate the payout by $160.72.

| USD | PREVIOUS | CURRENT |
|---|---:|---:|
| Gross sales | 895.32 | 1,072.33 |
| Total fees | 15.87 | 13.83 |
| Refunds | 5.50 | 23.83 |
| Net payable | 873.95 | 1,034.67 |

## Install and try

Python 3.10 or newer. The distribution is `pact-verify-sdk`. Import `pact_verify` in Python or run `pact-verify` from a terminal. Use a fresh virtual environment if you installed the 0.1.0 distribution from GitHub. Both distributions use the same import path.

```sh
python -m pip install pact-verify-sdk==0.3.0
# Or install directly from the tag
python -m pip install "git+https://github.com/gordeilukianoff-ui/pact-verify.git@v0.3.0"
```

## Check a panel of model replies (0.3)

```python
from pact_verify import verify_panel

text = """Settlement X USD
Item CURRENT PREVIOUS
Gross sales 1512.94 3532.75
Total fees 23.43 30.65
Refunds 52.33 54.12
Net payable 1437.28 3447.98"""

votes = {"a": "1437.28", "b": "$1,437.28", "c": "1437.28", "d": None}
report = verify_panel(text, votes, required=3)
assert report.result.reason == "arithmetic_mismatch"
assert report.result.decision == "review"
```

Pass the complete roster (2–128 distinct names), including missing votes as `None`. The default requires unanimity. A custom threshold must exceed half the roster. Use plain two-decimal USD amounts, optionally with a dollar sign or comma grouping. Malformed replies abstain. The leading vote count is available even when there is no quorum. A candidate is never authorization to pay.

This entry point uses the strict two-period settlement format. It checks the CURRENT row and arithmetic after voting. Correlated errors that preserve the equation may pass. Damaged labels can send correct candidates to review. Voter identities and independence cannot be inferred from the strings.

## Check a named period

```python
from pact_verify import Verifier

document = """Settlement Q01 EUR
Item 2025-Q4 2026-Q1 2026-Q2
Gross sales 120.00 123.04 150.00
Total fees 5.00 5.14 6.10
Refunds 3.00 0.00 0.01
Net payable 112.00 117.90 143.89"""

check = Verifier().check
extraction = {"net_payable": "143.89", "period": "2026-Q2", "currency": "EUR"}
assert check(document, extraction).decision == "accept"

# A recognizer changes a digit. The extraction agrees with the bad transcript.
bad = document.replace("143.89", "143.99")
report = check(bad, {**extraction, "net_payable": "143.99"})
assert report.issues == ("arithmetic_mismatch",)
assert report.evidence.printed_cents == 14399
assert report.evidence.calculated_cents == 14389
```

The checker compares the proposed payout with the printed amount and recomputes gross sales minus total fees and refunds in integer cents. It checks the selected column only. The report lists all failed comparisons after parsing. For structural failures, it returns the first blocking reason with no evidence. The checker never guesses a missing digit or repairs a damaged heading.

- Use the rows described below. Period names must be unique. Supported labels include `CURRENT`, `PREVIOUS`, `YYYY`, `YYYY-MM` and `YYYY-Q1` through `YYYY-Q4`. The extraction defaults to `CURRENT`. The caller decides which period to request.
- Supply one of `net_payable` or `amount`, plus `currency`. Optional one-based `source_line` counts text lines or table rows. Optional `source_column` counts amount columns only. The checker flags any tie with the selected net amount.
- Supported two-decimal codes are USD, EUR, GBP, CAD, AUD, CHF, NZD, BRL, MXN, INR, CNY, SGD, HKD, PLN, THB, RUB and PAB. No currency conversion. For amounts such as `1.234,56`, use `Verifier(decimal_separator=",")` for both source and extraction.

### Local files

Strings always mean document text. Pass a `pathlib.Path` in Python to read a trusted local file. The SDK also accepts arrays of rows of strings. The first row has three cells, for example `["Settlement", "Q01", "EUR"]`. Every subsequent row has a label and one cell per period.

```python
from pathlib import Path
from pact_verify import Verifier

report = Verifier().check(
    Path("examples/quarterly.csv"),
    {"amount": "117.90", "period": "2026-Q1", "currency": "EUR"},
)
assert report.evidence.source_column == 2
```

| Format | Constraints |
|---|---|
| TXT, CSV, JSON | UTF-8. Use comma-delimited CSV or a JSON array of rows. |
| XLSX | One visible sheet with text cells. Formula, error and numeric cells require review. |
| PDF | One unencrypted page with a text layer. Layout extraction must preserve the table. |
| PNG, JPEG | One image up to 12 megapixels. Requires local Tesseract with English data. |

Install optional file readers with `python -m pip install ".[files]"` from a checkout. The 8 MiB file limit and parser checks are intended for trusted local documents. Isolate third-party file parsers if processing untrusted inputs. Scanned PDF pages must first be exported as images. Unreadable inputs and missing dependencies return review decisions.

### Legacy two-period USD interface

```python
from pact_verify import verify

document = """Settlement C11 USD
Item PREVIOUS CURRENT
Gross sales 895.32 1072.33
Total fees 15.87 13.83
Refunds 5.50 23.83
Net payable 873.95 1034.67"""

r = verify(document, {"amount": "873.95", "currency": "USD"})
assert (r.decision, r.reason) == ("review", "period_mismatch")
assert r.evidence.current_cents == 103467
assert r.evidence.source_line == 6
```

### Legacy input contract

Supply one UTF-8 statement, at most 65,536 characters. Start with `Settlement <id> USD`, then `Item` and exactly one each of `CURRENT` and `PREVIOUS` in either order. Use whitespace or vertical bars as separators. Include the four rows above once, in any order. Optional rows are `Reserve excl.` and a pair of `Network fee` and `Service fee` that sum to total fees. The reserve is excluded. Row labels are case-sensitive.

Use unsigned two-decimal strings with optional comma thousands separators. Floating point inputs, currency symbols in cells, ambiguous headers, unknown rows and equal payouts go to review. Optional `source_line` counts physical lines from 1, including blank lines. Optional `source_column` is 1 or 2, excluding the row label. Only the current column is reconciled.

`accept` means the extracted amount matches these checks. A corrupted source can still satisfy every check. The legacy API accepts text only. Neither API authorizes a payment or initiates a transfer. Keep a human review path and test on your layouts before deployment.

## CLI and HTTP

Use `pact-verify examples/quarterly.json` or POST the same JSON to `/check` for the new interface. Both accept a `document` string or table, an `extraction` object and optional `decimal_separator`. Neither interface opens paths supplied inside JSON. The legacy example below uses `prediction` instead.

```sh
pact-verify examples/statement.json
cat examples/statement.json | pact-verify
python -m pip install ".[api]"
uvicorn pact_verify.api:app --host 127.0.0.1 --no-access-log
# In a second terminal
curl -sS http://127.0.0.1:8000/verify -H 'Content-Type: application/json' --data-binary @examples/statement.json
```

CLI exit codes are 0 for accept, 1 for review, 2 for bad input. API endpoints return 200 for decisions and 422 for malformed envelopes. Interactive docs are at /docs. For Docker run `docker build -t pact-verify .` and `docker run --rm -p 127.0.0.1:8000:8000 pact-verify`. This service has no authentication. Keep it on a trusted local interface.

## Four-view check

`verify_cycle(document, predictions)` and POST /cycle take the original document and four prediction objects keyed by `00` (original), `10` (exchange headers), `01` (exchange numeric columns) and `11` (both). Keep row order fixed. The two off-diagonal answers should match the previous amount. The original and joint answers must equal the current amount. The caller creates the variants. The library cannot establish what a model actually saw.

## Reproduction

- [When Both Columns Balance](https://doi.org/10.5281/zenodo.25765332) contains the earlier paper, 20,000 recorded responses and the original scoring rules. This library has stricter input requirements. The paper's rates do not measure this package.
- [Four-model consensus study](https://github.com/gordeilukianoff-ui/pact-verify/tree/main/research) reports 100,000 responses on 5,000 synthetic statements. On shared OCR text, all four models agreed on a supported amount 270 times. In 49 cases that amount was wrong.
- Run `python -m pip install ".[api,test]"` and `python -m pytest -q` from a checkout.

Library and tests under MIT. Research materials have separate terms in the research directory.
