import argparse
import json
import sys
from pathlib import Path

from .core import verify, verify_cycle
from .verifier import Verifier


def main():
    parser = argparse.ArgumentParser(
        description="Check a settlement extraction in JSON."
    )
    parser.add_argument(
        "input", nargs="?", default="-", help="JSON file, or - for stdin"
    )
    args = parser.parse_args()
    try:
        payload = json.loads(
            sys.stdin.read()
            if args.input == "-"
            else Path(args.input).read_text(encoding="utf-8")
        )
        if not isinstance(payload, dict) or set(payload) not in (
            {"document", "prediction"},
            {"document", "predictions"},
            {"document", "extraction"},
            {"document", "extraction", "decimal_separator"},
        ):
            raise ValueError
        if "extraction" in payload:
            result = Verifier(
                decimal_separator=payload.pop("decimal_separator", ".")
            ).check(**payload)
        else:
            result = (verify_cycle if "predictions" in payload else verify)(**payload)
    except (OSError, ValueError):
        print('{"error":"invalid_input"}', file=sys.stderr)
        return 2
    print(json.dumps(result.to_dict()))
    return int(result.decision != "accept")
