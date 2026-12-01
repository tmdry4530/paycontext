"""Precedent-based approve/deny explanations, including from the committed store."""

from __future__ import annotations

from pathlib import Path

import pytest

from paycontext.explain import explain_intent, recommendation_from_outcomes
from paycontext.seed import SEED_INTENTS, seed_store
from paycontext.store import connect_store, engine_versions

REPO = Path(__file__).resolve().parents[1]
COMMITTED_STORE = REPO / "demo" / "store.rl"

PENDING_CASES = [
    ("i-pending-blocked", "deny", "i-100", "d-100"),
    ("i-pending-ok", "approve", "i-200", "d-200"),
    ("i-pending-new", "review", None, None),
]


@pytest.fixture()
def seeded_store(tmp_path: Path) -> Path:
    path = tmp_path / "store.rl"
    seed_store(path, fresh=True)
    return path


def test_relate_engine_is_1_5_0():
    import relate

    assert relate.__version__ == "1.5.0"
    rows = engine_versions()
    relate_row = next(row for row in rows if row["name"] == "Relate")
    assert "1.5.0" in relate_row["versions"]


def test_recommendation_rule_is_deterministic():
    assert recommendation_from_outcomes(["deny", "approve"]) == "deny"
    assert recommendation_from_outcomes(["approve"]) == "approve"
    assert recommendation_from_outcomes([]) == "review"


@pytest.mark.parametrize("intent_id, expected, past_id, decision_id", PENDING_CASES)
def test_explain_pending_intents_on_fresh_seed(
    seeded_store: Path, intent_id: str, expected: str, past_id: str | None, decision_id: str | None
):
    conn = connect_store(seeded_store, read_only=True)
    try:
        result = explain_intent(conn, intent_id)
    finally:
        conn.close()

    assert result["recommendation"] == expected
    assert result["explanation"].startswith(f"Recommend {expected} for intent {intent_id}")
    # Running the query twice yields the same explanation text.
    conn = connect_store(seeded_store, read_only=True)
    try:
        again = explain_intent(conn, intent_id)
    finally:
        conn.close()
    assert again["explanation"] == result["explanation"]

    if expected == "review":
        assert result["precedents"] == []
        assert "No graph path to a prior Decision" in result["explanation"]
        return

    cited = [row["past_intent_id"] for row in result["precedents"]]
    assert past_id in cited
    decision_ids = [row["decision_id"] for row in result["precedents"]]
    assert decision_id in decision_ids
    path = result["precedents"][0]
    assert path["payee_handle"] == SEED_INTENTS[intent_id]["payee"]
    assert f"-[:DECIDED_IN]->(Decision {decision_id}" in result["explanation"]
    assert f"(Payee {path['payee_handle']})" in result["explanation"]


@pytest.mark.parametrize("intent_id, expected, past_id, decision_id", PENDING_CASES)
def test_committed_store_explains_the_same_cases(
    intent_id: str, expected: str, past_id: str | None, decision_id: str | None
):
    assert COMMITTED_STORE.is_file(), (
        "demo/store.rl is missing; run: python scripts/seed.py"
    )
    conn = connect_store(COMMITTED_STORE, read_only=True)
    try:
        result = explain_intent(conn, intent_id)
        counts = conn.execute(
            "MATCH (n) RETURN count(n) AS nodes"
        ).fetchone()
        rels = conn.execute(
            "MATCH ()-[r]->() RETURN count(r) AS rels"
        ).fetchone()
    finally:
        conn.close()

    assert result["recommendation"] == expected
    if past_id:
        assert past_id in [row["past_intent_id"] for row in result["precedents"]]
        assert decision_id in [row["decision_id"] for row in result["precedents"]]
    else:
        assert result["precedents"] == []
    # Seed graph is small but non-empty; guards a truncated or empty committed file.
    assert counts["nodes"] >= 20
    assert rels["rels"] >= 20


def test_unknown_intent_raises(seeded_store: Path):
    conn = connect_store(seeded_store, read_only=True)
    try:
        with pytest.raises(KeyError, match="no Intent"):
            explain_intent(conn, "i-does-not-exist")
    finally:
        conn.close()
