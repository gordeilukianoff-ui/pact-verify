import hashlib
import io
import json
import os
import random
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

fontpath = os.environ.get(
    "STUDY_FONT", "/System/Library/Fonts/Supplemental/Courier New.ttf"
)


def cash(n):
    return f"{n // 100}.{n % 100:02d}"


def account(r):
    g = r.randrange(50000, 980000)
    f = r.randrange(100, 4000)
    a = r.randrange(0, 9000)
    return [g, f, a, g - f - a, f // 3, f - f // 3, r.randrange(300, 5000)]


def case(i):
    r = random.Random(951729 + i)
    while True:
        pair = [account(r), account(r)]
        if len(set(pair[0] + pair[1])) == 14:
            break
    layout = i % 5
    base = (i // 5) % 2
    hard = (i // 10) % 2
    order = [
        [0, 1, 2, 3],
        [3, 2, 1, 0, 6],
        [0, 4, 5, 1, 2, 3],
        [6, 0, 2, 1, 3],
        [4, 5, 1, 3, 6, 2, 0],
    ][layout]
    labels = [
        "Gross sales",
        "Total fees",
        "Refunds",
        "Net payable",
        "Network fee",
        "Service fee",
        "Reserve excl.",
    ]
    doc = {
        "id": i,
        "layout": layout,
        "hard": hard,
        "base": base,
        "amounts": pair,
        "variants": {},
    }
    for h, v in [(0, 0), (1, 0), (0, 1), (1, 1)]:
        key = str(h) + str(v)
        left = base ^ h
        a = base ^ v
        sep = ["  ", " | ", "   ", "  ", " | "][layout]

        def row(x, y, z, sep=sep):
            return f"{x:14}{sep}{y:>9}{sep}{z:>9}"

        heads = ["CURRENT", "PREVIOUS"]
        lines = [f"Settlement C{i:04}   USD", row("Item", heads[left], heads[1 - left])]
        lines += [row(labels[j], cash(pair[a][j]), cash(pair[1 - a][j])) for j in order]
        img = Image.new("L", (820, len(lines) * 36 + 34), 255)
        draw = ImageDraw.Draw(img)
        font = ImageFont.truetype(fontpath, 28)
        for k, s in enumerate(lines):
            assert draw.textlength(s, font=font) < 795
            draw.text((15, 12 + k * 36), s, font=font, fill=18)
        w = [372, 292][hard]
        im = (
            img.rotate(0.65, resample=Image.Resampling.BILINEAR, fillcolor=255)
            .resize((w, round(img.height * w / 820)), Image.Resampling.LANCZOS)
            .filter(ImageFilter.GaussianBlur([0.4, 0.53][hard]))
        )
        arr = np.asarray(im).astype(float) + np.random.default_rng(i + 951729).normal(
            0, [8, 13][hard], (im.height, im.width)
        )
        im = Image.fromarray(arr.clip(0, 255).astype("uint8")).resize(
            img.size, Image.Resampling.BICUBIC
        )
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        data = buf.getvalue()
        ocr = (
            subprocess.check_output(
                ["tesseract", "stdin", "stdout", "-l", "eng", "--psm", "6"],
                input=data,
                stderr=subprocess.DEVNULL,
                timeout=30,
            )
            .decode()
            .strip()
        )
        doc["variants"][key] = {
            "text": "\n".join(lines),
            "ocr": ocr,
            "png_sha256": hashlib.sha256(data).hexdigest(),
            "target": cash(pair[h ^ v][3]),
        }
    return doc


if __name__ == "__main__":
    os.environ["OMP_THREAD_LIMIT"] = "1"
    path = Path("documents.jsonl")
    start = len(path.read_text().splitlines()) if path.exists() else 0
    with path.open("a") as f, ThreadPoolExecutor(max_workers=3) as pool:
        for d in pool.map(case, range(start, 5000)):
            print(json.dumps(d), file=f, flush=True)
