"""Replay from a local database or exported JSONL in a clean data directory."""

import argparse
import csv
import hashlib
import json
import math
import re
import sqlite3
from collections import Counter
from pathlib import Path

from collect import MODELS, OPTIONS, ROOT, TASK, VIEWS, prompt

MONEY = r"(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)\.[0-9]{2}"


def cents(s):
    return int(s.replace(",", "").replace(".", ""))


def parse(s):
    match = re.fullmatch(r"\s*\$?\s*(" + MONEY + r")\s*", s)
    return cents(match[1]) if match else None


def present(s):
    return {cents(v) for v in re.findall(r"(?<![\d.,+-])(" + MONEY + r")(?![\d.,])", s)}


def vote(values, k):
    return next(
        (v for v, n in Counter(values).items() if v is not None and n >= k), None
    )


def wilson(x, n):
    if not n:
        return ("", "")
    p = x / n
    z = 1.959964
    b = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)
    return tuple(
        round((p + z * z / (2 * n) + sign * b) / (1 + z * z / n), 6) for sign in [-1, 1]
    )


def records():
    if Path("study.db").exists():
        db = sqlite3.connect("file:study.db?mode=ro", uri=True)
        db.row_factory = sqlite3.Row
        for row in db.execute("SELECT * FROM replies ORDER BY id,model,view"):
            yield dict(row)
    else:
        with open("replies.jsonl") as f:
            for line in f:
                yield json.loads(line)


def run(partial):
    meta = json.loads(Path("run.json").read_text())
    if (
        meta["prompt"] != TASK
        or meta["options"] != OPTIONS
        or meta["protocol"]
        != hashlib.sha256((ROOT / "protocol.md").read_bytes()).hexdigest()
    ):
        raise ValueError("Protocol mismatch")
    docs = {}
    with open("documents.jsonl") as f:
        for line in f:
            if partial and not line.endswith("\n"):
                break
            d = json.loads(line)
            if d["id"] != len(docs) or d["id"] >= 5000:
                raise ValueError("Statement order")
            docs[d["id"]] = d
    rows = {}
    for r in records():
        i, m, v = r["id"], r["model"], r["view"]
        key = i, m, v
        if m not in MODELS or v not in VIEWS or key in rows or i not in docs:
            raise ValueError(key)
        if r["prompt_hash"] != hashlib.sha256(prompt(docs[i], v).encode()).hexdigest():
            raise ValueError(key)
        rows[key] = r
    if not partial and len(rows) != 100000:
        raise ValueError("Incomplete study")
    stop = 0
    while stop + 100 <= len(docs) and all(
        (i, m, v) in rows
        for i in range(stop, stop + 100)
        for m in MODELS
        for v in VIEWS
    ):
        stop += 100
    if not stop:
        raise ValueError("No complete block")
    prefix = "interim-" if partial else ""
    counts = {}
    errors = []
    for i in range(stop):
        d = docs[i]
        src = {
            v: present(
                d["variants"]["00"]["text"] if v == "clean" else d["variants"][v]["ocr"]
            )
            for v in VIEWS
        }
        values = {}
        for m in MODELS:
            answers = {v: parse(rows[i, m, v]["reply"]) for v in VIEWS}
            values[m] = {v: a if a in src[v] else None for v, a in answers.items()}
            a, b, c, e = [values[m][v] for v in VIEWS[1:]]
            values[m]["cycle"] = (
                a if None not in (a, b, c, e) and a == e and b == c and a != b else None
            )
        gold = cents(d["variants"]["00"]["target"])
        prev = cents(d["variants"]["10"]["target"])
        for v in ["clean", "00", "cycle"]:
            predictions = {m: values[m][v] for m in MODELS}
            rulings = {f"vote{k}": vote(predictions.values(), k) for k in (3, 4)}
            for name, amount in (predictions | rulings).items():
                acc = counts.setdefault((v, name), Counter())
                if amount is None:
                    continue
                acc["accepted"] += 1
                if amount != gold:
                    acc["wrong"] += 1
                    absent = gold not in src["clean" if v == "clean" else "00"]
                    acc["absent"] += absent
                    acc["previous"] += amount == prev
                    errors.append([i, v, name, amount, gold, absent, amount == prev])
    with open(prefix + "errors.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(
            [
                "id",
                "view",
                "rule",
                "predicted_cents",
                "gold_cents",
                "gold_absent",
                "previous",
            ]
        )
        out.writerows(errors)
    with open(prefix + "summary.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(
            [
                "view",
                "rule",
                "cases",
                "accepted",
                "wrong",
                "review",
                "coverage",
                "risk",
                "lo95",
                "hi95",
                "wrong_gold_absent",
                "wrong_previous",
            ]
        )
        for (v, name), c in counts.items():
            a, w = c["accepted"], c["wrong"]
            out.writerow(
                [
                    v,
                    name,
                    stop,
                    a,
                    w,
                    stop - a,
                    a / stop,
                    w / a if a else "",
                    *wilson(w, a),
                    c["absent"],
                    c["previous"],
                ]
            )
    if not partial:
        with open("replies.tmp", "w") as f:
            for key in sorted(rows):
                print(json.dumps(rows[key]), file=f)
        Path("replies.tmp").replace("replies.jsonl")
    print(f"{len(rows)} verified replies, {stop} fully matched documents")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--partial", action="store_true")
    run(p.parse_args().partial)
