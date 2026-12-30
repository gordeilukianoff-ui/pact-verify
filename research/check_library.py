"""Check period selection against generated clean text, without calling models."""

import json
from itertools import islice
from pathlib import Path

from pact_verify import verify


def check(path, limit=1000):
    total = 0
    with Path(path).open(encoding="utf-8") as source:
        for i, line in enumerate(islice(source, limit)):
            record = json.loads(line)
            if record["id"] != i:
                raise ValueError("Unexpected document order")
            views = record["variants"]
            for view in ("00", "10", "01", "11"):
                other = ("1" if view[0] == "0" else "0") + view[1]
                for key, expected in (
                    (view, ("accept", "verified")),
                    (other, ("review", "period_mismatch")),
                ):
                    result = verify(
                        views[view]["text"],
                        {"amount": views[key]["target"], "currency": "USD"},
                    )
                    if (result.decision, result.reason) != expected:
                        raise ValueError((i, view, key, result.reason))
                total += 1
    if total != 4 * limit:
        raise ValueError("Incomplete input")
    print(f"{total} verified current payouts, {total} previous payouts flagged")


if __name__ == "__main__":
    check("documents.jsonl")
