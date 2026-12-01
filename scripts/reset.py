#!/usr/bin/env python3
"""Copy the committed demo/store.rl into the gitignored working copy.

Demo and loop commands write only to the working copy. This command is the
supported way to start (or restart) a demo from the seed snapshot.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from paycontext.store import (  # noqa: E402
    DEFAULT_WORK_STORE,
    reset_work_store,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--work",
        default=str(DEFAULT_WORK_STORE),
        help="working-copy path relative to the repo root (default: demo/work/store.rl)",
    )
    args = parser.parse_args(argv)
    path = reset_work_store(root=ROOT, work=args.work)
    try:
        shown = path.relative_to(ROOT)
    except ValueError:
        shown = path.name
    print(f"reset {shown} ({path.stat().st_size} bytes) from demo/store.rl")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
