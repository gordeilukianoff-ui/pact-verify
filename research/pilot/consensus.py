"""Post hoc analysis. Run with Python 3.10+ and decisions.csv from Zenodo 25765332."""

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path


def vote(rows, field, threshold):
    counts = Counter(row[field] for row in rows.values() if row[field])
    return next((v for v, n in counts.items() if n >= threshold), "")


def run(path):
    groups = defaultdict(dict)
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            if row["split"] == "test":
                key = row["view"], int(row["id"])
                assert row["model"] not in groups[key]
                groups[key][row["model"]] = row
    ids = {i for (v, i), rows in groups.items() if v == "ocr" and len(rows) == 3}
    assert len(ids) == 400 and ids == {
        i for (v, i), rows in groups.items() if v == "text" and len(rows) == 3
    }
    out = Path(__file__).resolve().parent
    with (
        (out / "summary.csv").open("w", newline="") as sf,
        (out / "errors.csv").open("w", newline="") as ef,
    ):
        s, e = csv.writer(sf), csv.writer(ef)
        s.writerow(
            [
                "view",
                "rule",
                "cases",
                "accepted",
                "correct",
                "wrong",
                "review",
                "wrong_pct_of_accepted",
            ]
        )
        e.writerow(
            [
                "view",
                "rule",
                "id",
                "predicted_cents",
                "gold_cents",
                "matches_previous",
                "gold_visible",
            ]
        )
        for v in ["ocr", "text"]:
            for rule in [
                "Single-2",
                "Single-3",
                "Present-2",
                "Present-3",
                "Qwen-Present",
                "Qwen-Cycle",
            ]:
                accepted = wrong = 0
                for i in sorted(ids):
                    rows = groups[v, i]
                    assert len({(r["gold"], r["prior"]) for r in rows.values()}) == 1
                    q = next(r for m, r in rows.items() if m.startswith("qwen"))
                    field, k = rule.split("-")
                    value = q[k] if field == "Qwen" else vote(rows, field, int(k))
                    if not value:
                        continue
                    accepted += 1
                    if value != q["gold"]:
                        wrong += 1
                        e.writerow(
                            [
                                v,
                                rule,
                                i,
                                value,
                                q["gold"],
                                value == q["prior"],
                                q["visible"],
                            ]
                        )
                s.writerow(
                    [
                        v,
                        rule,
                        len(ids),
                        accepted,
                        accepted - wrong,
                        wrong,
                        len(ids) - accepted,
                        round(100 * wrong / accepted, 2) if accepted else "",
                    ]
                )


if __name__ == "__main__":
    run(sys.argv[1] if len(sys.argv) > 1 else "decisions.csv")
