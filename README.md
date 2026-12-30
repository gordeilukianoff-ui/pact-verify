# PACT Verify

A Python library for checking a proposed payout against a two-period settlement. The same checks run from the command line and a local HTTP service. The core uses the standard library and never sends documents to an inference service.

In the [example](https://github.com/gordeilukianoff-ui/pact-verify/blob/main/examples/statement.json), both columns reconcile. Copying the previous net instead of the current one would understate the payout by $160.72.

| USD | PREVIOUS | CURRENT |
|---|---:|---:|
| Gross sales | 895.32 | 1,072.33 |
| Total fees | 15.87 | 13.83 |
| Refunds | 5.50 | 23.83 |
| Net payable | 873.95 | 1,034.67 |

## Install and try

Python 3.10 or newer. From a checkout, run `python -m pip install .`. To install the tagged release directly:

```sh
python -m pip install "pact-verify @ git+https://github.com/gordeilukianoff-ui/pact-verify.git@v0.1.0"
```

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

## Input contract

Supply one UTF-8 statement, at most 65,536 characters. Start with `Settlement <id> USD`, then `Item` and exactly one each of `CURRENT` and `PREVIOUS` in either order. Use whitespace or vertical bars as separators. Include the four rows above once, in any order. Optional rows are `Reserve excl.` and a pair of `Network fee` and `Service fee` that sum to total fees. The reserve is excluded. Row labels are case-sensitive.

Use unsigned two-decimal strings with optional comma thousands separators. Floating point inputs, currency symbols in cells, ambiguous headers, unknown rows and equal payouts go to review. Optional `source_line` counts physical lines from 1, including blank lines. Optional `source_column` is 1 or 2, excluding the row label. Only the current column is reconciled.

`accept` means the extracted amount matches these checks. A corrupted source can still satisfy every check. This package does not perform OCR, certify a payment or initiate any transfer. Keep a human review path and test on your layouts before deployment.

## CLI and HTTP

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
- [Four-model consensus study](https://github.com/gordeilukianoff-ui/pact-verify/tree/main/research) tracks a separate experiment with a target of 100,000 new responses.
- Run `python -m pip install ".[api,test]"` and `python -m pytest -q` from a checkout.

Library and tests under MIT. Research materials have separate terms in the research directory.
