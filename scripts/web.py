#!/usr/bin/env python3
"""Serve the PayContext demo on localhost only. Does not deploy anything."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from paycontext.store import DEFAULT_WORK_STORE  # noqa: E402
from paycontext.web import DEFAULT_HOST, DEFAULT_PORT, serve  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--database", default=str(DEFAULT_WORK_STORE))
    args = parser.parse_args(argv)
    try:
        httpd = serve(host=args.host, port=args.port, store=args.database, root=ROOT)
    except (PermissionError, ValueError) as exc:
        print(exc, file=sys.stderr)
        return 1
    host, port = httpd.server_address[:2]
    print(f"PayContext demo listening on http://{host}:{port}/  (localhost only)")
    print("Working store is the gitignored copy at demo/work/store.rl")
    print("Ctrl-C to stop. Nothing is deployed.")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nstopped")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
