#!/usr/bin/env python3
"""Regenerate demo/store.rl from the committed seed graph."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from paycontext.seed import DEFAULT_RELATIVE_STORE, seed_store  # noqa: E402
from paycontext.store import engine_versions  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        default=str(DEFAULT_RELATIVE_STORE),
        help="path to the single-file Relate store (default: demo/store.rl)",
    )
    args = parser.parse_args(argv)
    output = Path(args.output)
    if not output.is_absolute():
        output = ROOT / output
    path = seed_store(output, fresh=True)
    size = path.stat().st_size
    versions = engine_versions()
    print(f"wrote {path.relative_to(ROOT)} ({size} bytes)")
    for row in versions:
        print(f"engine {row['name']}: {row['versions']} ({row['edition']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
