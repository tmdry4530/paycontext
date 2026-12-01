#!/usr/bin/env python3
"""Print a deterministic precedent explanation for one seeded Intent id."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from paycontext.explain import explain_intent  # noqa: E402
from paycontext.seed import DEFAULT_RELATIVE_STORE, DEFAULT_TOLERANCE  # noqa: E402
from paycontext.store import connect_store  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("intent_id", help="Intent.id already present in the store")
    parser.add_argument(
        "--database",
        default=str(DEFAULT_RELATIVE_STORE),
        help="path to the single-file Relate store (default: demo/store.rl)",
    )
    parser.add_argument("--tolerance", type=float, default=DEFAULT_TOLERANCE)
    parser.add_argument("--json", action="store_true", help="print the raw result dict")
    args = parser.parse_args(argv)
    database = Path(args.database)
    if not database.is_absolute():
        database = ROOT / database
    conn = connect_store(database, read_only=True)
    try:
        result = explain_intent(conn, args.intent_id, tolerance=args.tolerance)
    finally:
        conn.close()
    if args.json:
        print(json.dumps(result, indent=2, default=str))
    else:
        print(result["explanation"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
