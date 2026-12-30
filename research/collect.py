import hashlib
import json
import random
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

MODELS = ["llama3.2:1b", "gemma3:1b", "smollm2:360m", "qwen3.5:4b"]
TASK = "Copy the CURRENT period's Net payable amount. Ignore PREVIOUS. Return just the printed decimal with two places, or ? if illegible. Do not calculate.\n"
OPTIONS = {"temperature": 0, "seed": 17, "num_ctx": 1024, "num_predict": 16}
client = build_opener(ProxyHandler({}))


def api(route, data=None):
    req = Request(
        "http://127.0.0.1:11434/api/" + route,
        None if data is None else json.dumps(data).encode(),
        {"Content-Type": "application/json"},
    )
    with client.open(req, timeout=120) as f:
        return json.load(f)


ROOT = Path(__file__).resolve().parent
VIEWS = ["clean", "00", "10", "01", "11"]


def prompt(doc, view):
    return TASK + (
        doc["variants"]["00"]["text"]
        if view == "clean"
        else doc["variants"][view]["ocr"]
    )


def run():
    tags = {m["name"]: m["digest"] for m in api("tags")["models"]}
    meta = {
        "models": {m: tags[m] for m in MODELS},
        "prompt": TASK,
        "options": OPTIONS,
        "version": api("version"),
        "protocol": hashlib.sha256((ROOT / "protocol.md").read_bytes()).hexdigest(),
    }
    path = Path("run.json")
    if path.exists() and json.loads(path.read_text()) != meta:
        raise ValueError("Run metadata changed")
    if not path.exists():
        path.write_text(json.dumps(meta, indent=2))
    db = sqlite3.connect("study.db")
    db.execute("PRAGMA journal_mode=WAL")
    db.execute(
        "CREATE TABLE IF NOT EXISTS replies(id INTEGER,model TEXT,view TEXT,reply TEXT,stop TEXT,tokens INTEGER,ns INTEGER,utc TEXT,prompt_hash TEXT,PRIMARY KEY(id,model,view))"
    )
    done = set(db.execute("SELECT id,model,view FROM replies"))
    with open("documents.jsonl") as src:
        for start in range(0, 5000, 100):
            docs = []
            for i in range(start, start + 100):
                pos = src.tell()
                while not (line := src.readline()).endswith("\n"):
                    time.sleep(2)
                    src.seek(pos)
                d = json.loads(line)
                if d["id"] != i:
                    raise ValueError("Unexpected statement order")
                docs.append(d)
            for model in MODELS:
                for doc in docs:
                    views = VIEWS.copy()
                    random.Random(2601 + doc["id"]).shuffle(views)
                    for view in views:
                        key = (doc["id"], model, view)
                        if key in done:
                            continue
                        task = prompt(doc, view)
                        for attempt in range(12):
                            try:
                                res = api(
                                    "generate",
                                    {
                                        "model": model,
                                        "prompt": task,
                                        "options": OPTIONS,
                                        "stream": False,
                                        "think": False,
                                    },
                                )
                                if (
                                    not res["done"]
                                    or res["model"] != model
                                    or not isinstance(res["response"], str)
                                ):
                                    raise ValueError("Invalid completion")
                                break
                            except Exception as exc:
                                print(type(exc).__name__, key, flush=True)
                                if attempt == 11:
                                    raise
                                time.sleep(min(60, 2**attempt))
                        with db:
                            db.execute(
                                "INSERT INTO replies VALUES (?,?,?,?,?,?,?,?,?)",
                                (
                                    *key,
                                    res["response"],
                                    res.get("done_reason"),
                                    res.get("eval_count"),
                                    res["total_duration"],
                                    res["created_at"],
                                    hashlib.sha256(task.encode()).hexdigest(),
                                ),
                            )
                        done.add(key)
                        if len(done) % 100 == 0:
                            print(
                                datetime.now(timezone.utc), len(done), model, flush=True
                            )


if __name__ == "__main__":
    run()
