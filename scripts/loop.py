#!/usr/bin/env python3
"""Propose a payout, print the graph judgment, and optionally apply a decision.

Writes only the working copy (default: demo/work/store.rl). Refuses to open
the committed demo/store.rl for write. Use scripts/reset.py to refresh the
working copy from the seed snapshot.

Non-interactive use: pass --approve or --deny. With neither flag, an
interactive prompt is used when stdin is a TTY; otherwise the process exits
after printing the recommendation (exit 2) so tests cannot hang.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from paycontext.loop import apply_decision, judge_intent, run_cycle  # noqa: E402
from paycontext.store import (  # noqa: E402
    DEFAULT_WORK_STORE,
    connect_store,
    ensure_work_store,
    require_writable_store,
)


def _print_judgment(judgment: dict) -> None:
    print(judgment["explanation"])
    policy = judgment.get("policy") or {}
    for note in policy.get("notes") or []:
        print(f"Policy: {note}")


def _prompt_decision() -> str | None:
    if not sys.stdin.isatty():
        return None
    raw = input("Human decision [approve/deny/skip]: ").strip().lower()
    if raw in {"a", "approve", "yes", "y"}:
        return "approve"
    if raw in {"d", "deny", "no", "n"}:
        return "deny"
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    propose = sub.add_parser("propose", help="create an intent, judge it, optionally decide")
    propose.add_argument("--payee", required=True)
    propose.add_argument("--amount", required=True, type=float)
    propose.add_argument("--currency", default="USD")
    propose.add_argument("--database", default=str(DEFAULT_WORK_STORE))
    propose.add_argument("--approve", action="store_true")
    propose.add_argument("--deny", action="store_true")
    propose.add_argument("--actor", default="Sam")
    propose.add_argument("--json", action="store_true")

    decide = sub.add_parser("decide", help="apply a human decision to a pending intent")
    decide.add_argument("intent_id")
    decide.add_argument("--database", default=str(DEFAULT_WORK_STORE))
    decide.add_argument("--approve", action="store_true")
    decide.add_argument("--deny", action="store_true")
    decide.add_argument("--actor", default="Sam")
    decide.add_argument("--json", action="store_true")

    judge = sub.add_parser("judge", help="print the current recommendation for an intent")
    judge.add_argument("intent_id")
    judge.add_argument("--database", default=str(DEFAULT_WORK_STORE))
    judge.add_argument("--json", action="store_true")

    args = parser.parse_args(argv)
    flags = (getattr(args, "approve", False), getattr(args, "deny", False))
    if flags[0] and flags[1]:
        parser.error("use only one of --approve or --deny")
    preset = "approve" if flags[0] else "deny" if flags[1] else None

    database = require_writable_store(args.database, root=ROOT)
    if args.command != "judge":
        if not database.exists():
            ensure_work_store(root=ROOT, work=database)

    if args.command == "propose":
        conn = connect_store(database)
        try:
            cycle = run_cycle(
                conn,
                payee_handle=args.payee,
                amount=args.amount,
                currency=args.currency,
                decision=preset,
                actor_name=args.actor,
            )
            if preset is None:
                choice = _prompt_decision()
                if choice is not None:
                    cycle["applied"] = apply_decision(
                        conn,
                        cycle["proposed"]["intent_id"],
                        choice,
                        judgment=cycle["judgment"],
                        actor_name=args.actor,
                    )
                    cycle["awaiting_human"] = False
        finally:
            conn.close()
        if args.json:
            print(json.dumps(cycle, indent=2, default=str))
        else:
            intent_id = cycle["proposed"]["intent_id"]
            print(f"Proposed intent {intent_id}")
            _print_judgment(cycle["judgment"])
            applied = cycle["applied"]
            if applied is None:
                print("Awaiting a human decision (--approve / --deny).")
                return 2
            print(f"Recorded {applied['outcome']} as {applied['decision_id']}")
            if applied["receipt"]:
                rec = applied["receipt"]
                print(
                    f"Mock rail receipt {rec['receipt_id']} "
                    f"({rec['status']}, {rec['external_id']})"
                )
            else:
                print("No receipt (denied; mock rail was not called).")
        return 0 if cycle["applied"] is not None else 2

    if args.command == "decide":
        if preset is None:
            parser.error("decide requires --approve or --deny")
        conn = connect_store(database)
        try:
            applied = apply_decision(
                conn, args.intent_id, preset, actor_name=args.actor
            )
        finally:
            conn.close()
        if args.json:
            print(json.dumps(applied, indent=2, default=str))
        else:
            print(f"Recorded {applied['outcome']} as {applied['decision_id']}")
            if applied["receipt"]:
                rec = applied["receipt"]
                print(
                    f"Mock rail receipt {rec['receipt_id']} "
                    f"({rec['status']}, {rec['external_id']})"
                )
        return 0

    # judge is read-only, but still not against the committed file via this CLI
    # so a typo cannot lock or alter the snapshot. Open read_only.
    if not database.exists():
        raise SystemExit(f"working store not found: {database}. Run scripts/reset.py")
    conn = connect_store(database, read_only=True)
    try:
        judgment = judge_intent(conn, args.intent_id)
    finally:
        conn.close()
    if args.json:
        print(json.dumps(judgment, indent=2, default=str))
    else:
        _print_judgment(judgment)
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except PermissionError as exc:
        print(exc, file=sys.stderr)
        raise SystemExit(1)
