"""Agent loop: propose, decide, write back, and the graph learns."""

from __future__ import annotations

from pathlib import Path

import pytest

from paycontext.loop import apply_decision, propose_intent, run_cycle
from paycontext.seed import seed_store
from paycontext.store import (
    connect_store,
    is_committed_store,
    require_writable_store,
    reset_work_store,
)

REPO = Path(__file__).resolve().parents[1]
COMMITTED = REPO / "demo" / "store.rl"


@pytest.fixture()
def store(tmp_path: Path) -> Path:
    path = tmp_path / "store.rl"
    seed_store(path, fresh=True)
    return path


def test_graph_learns_after_first_decision_is_written_back(store: Path):
    """A second similar intent gets a different recommendation after write-back."""
    conn = connect_store(store)
    try:
        first = run_cycle(conn, payee_handle="acme-learn", amount=42.0)
        assert first["awaiting_human"] is True
        assert first["applied"] is None
        assert first["judgment"]["recommendation"] == "review"
        assert first["judgment"]["precedents"] == []
        assert first["judgment"]["policy"]["id"] == "p-standard"

        written = apply_decision(
            conn,
            first["proposed"]["intent_id"],
            "approve",
            judgment=first["judgment"],
            actor_name="Sam",
        )
        assert written["outcome"] == "approve"
        assert written["receipt"] is not None
        assert written["receipt"]["status"] == "succeeded"
        assert written["receipt"]["external_id"].startswith("mock-")

        second = run_cycle(conn, payee_handle="acme-learn", amount=45.0)
        assert second["judgment"]["recommendation"] == "approve"
        cited = [row["past_intent_id"] for row in second["judgment"]["precedents"]]
        assert first["proposed"]["intent_id"] in cited
        decision_ids = [row["decision_id"] for row in second["judgment"]["precedents"]]
        assert written["decision_id"] in decision_ids
        assert first["proposed"]["intent_id"] in second["judgment"]["explanation"]
    finally:
        conn.close()


def test_denied_writeback_teaches_a_later_deny(store: Path):
    conn = connect_store(store)
    try:
        first = run_cycle(
            conn, payee_handle="acme-learn-deny", amount=30.0, decision="deny"
        )
        assert first["applied"]["outcome"] == "deny"
        assert first["applied"]["receipt"] is None
        second = run_cycle(conn, payee_handle="acme-learn-deny", amount=32.0)
        assert second["judgment"]["recommendation"] == "deny"
        cited = [row["past_intent_id"] for row in second["judgment"]["precedents"]]
        assert first["proposed"]["intent_id"] in cited
    finally:
        conn.close()


def test_cannot_decide_an_already_decided_intent(store: Path):
    conn = connect_store(store)
    try:
        cycle = run_cycle(
            conn, payee_handle="acme-twice", amount=20.0, decision="approve"
        )
        with pytest.raises(RuntimeError, match="not pending"):
            apply_decision(conn, cycle["proposed"]["intent_id"], "deny")
    finally:
        conn.close()


def test_run_cycle_one_shot_approve_creates_receipt(store: Path):
    conn = connect_store(store)
    try:
        cycle = run_cycle(
            conn, payee_handle="acme-oneshot", amount=18.0, decision="approve"
        )
        assert cycle["awaiting_human"] is False
        receipt = cycle["applied"]["receipt"]
        row = conn.execute(
            "MATCH (i:Intent {id: $id})-[:RECEIPTED]->(r:Receipt) "
            "RETURN r.external_id AS external_id, r.status AS status",
            {"id": cycle["proposed"]["intent_id"]},
        ).fetchone()
        assert receipt["external_id"] == row["external_id"]
        assert row["status"] == "succeeded"
    finally:
        conn.close()


def test_refuses_to_treat_committed_store_as_writable():
    assert is_committed_store(COMMITTED, root=REPO)
    with pytest.raises(PermissionError, match="committed"):
        require_writable_store(COMMITTED, root=REPO)
    with pytest.raises(PermissionError, match="committed"):
        require_writable_store("demo/store.rl", root=REPO)


def test_reset_work_store_does_not_change_the_committed_snapshot(tmp_path: Path):
    # Use a fake repo layout so the test never touches the real working copy
    # in a surprising way; also assert the real committed file is unchanged.
    before = COMMITTED.read_bytes()
    root = tmp_path / "repo"
    committed_dir = root / "demo"
    committed_dir.mkdir(parents=True)
    snapshot = committed_dir / "store.rl"
    snapshot.write_bytes(before)
    work = reset_work_store(root=root)
    assert work == root / "demo" / "work" / "store.rl"
    assert work.read_bytes() == before
    # Mutate only the working copy.
    work.write_bytes(before + b"\x00")
    assert snapshot.read_bytes() == before
    reset_work_store(root=root)
    assert work.read_bytes() == before
    assert COMMITTED.read_bytes() == before


def test_propose_rejects_non_positive_amount(store: Path):
    conn = connect_store(store)
    try:
        with pytest.raises(ValueError, match="amount"):
            propose_intent(conn, payee_handle="acme-x", amount=0)
    finally:
        conn.close()
