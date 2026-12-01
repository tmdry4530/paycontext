"""Agent payout loop: propose, judge, human decide, write the graph back."""

from __future__ import annotations

from paycontext.explain import explain_intent
from paycontext.ids import new_id, utc_now
from paycontext.mock_rail import execute_payout
from paycontext.seed import DEFAULT_TOLERANCE

DEFAULT_POLICY_ID = "p-standard"
DEFAULT_AGENT_ID = "agent-payer"
DEFAULT_RAIL_ID = "rail-mock"
DEFAULT_APPROVER_ID = "human-sam"
DEFAULT_APPROVER_NAME = "Sam"

PROPOSE_CYPHER = """
MERGE (payee:Payee {handle: $handle})
ON CREATE SET payee.id = $payee_id, payee.rail = 'mock'
WITH payee
MATCH (policy:Policy {id: $policy_id})
MATCH (agent:Agent {id: $agent_id})
MATCH (rail:Rail {id: $rail_id})
CREATE (task:Task {id: $task_id, summary: $summary, at: $at})
CREATE (quote:Quote {id: $quote_id, amount: $amount, currency: $currency, at: $at})
CREATE (intent:Intent {id: $intent_id, status: 'pending', amount: $amount, currency: $currency, at: $at})
CREATE (agent)-[:PROPOSED]->(task)
CREATE (task)-[:QUOTED]->(quote)-[:BECAME]->(intent)
CREATE (intent)-[:GOVERNED_BY]->(policy)
CREATE (intent)-[:PAYS]->(payee)
CREATE (intent)-[:VIA]->(rail)
RETURN intent.id AS intent_id,
       intent.amount AS amount,
       intent.currency AS currency,
       intent.status AS status,
       payee.id AS payee_id,
       payee.handle AS payee_handle,
       policy.id AS policy_id
"""

APPLY_DECISION_CYPHER = """
MATCH (intent:Intent {id: $intent_id})
WHERE intent.status = 'pending'
MATCH (intent)-[:GOVERNED_BY]->(:Policy)
MERGE (approver:Approver {id: $approver_id})
ON CREATE SET approver.kind = 'human', approver.name = $approver_name
SET approver.name = $approver_name, approver.kind = 'human'
CREATE (decision:Decision {
    id: $decision_id,
    outcome: $outcome,
    reason: $reason,
    at: $at
})
CREATE (intent)-[:DECIDED_IN]->(decision)-[:BY]->(approver)
SET intent.status = 'decided'
RETURN decision.id AS decision_id, intent.id AS intent_id, intent.status AS status
"""

CITE_CYPHER = """
MATCH (decision:Decision {id: $decision_id})
MATCH (past:Intent {id: $past_id})
CREATE (decision)-[:CITED]->(past)
RETURN past.id AS past_id
"""

RECEIPT_CYPHER = """
MATCH (intent:Intent {id: $intent_id})
CREATE (receipt:Receipt {
    id: $receipt_id,
    status: $status,
    at: $at,
    external_id: $external_id
})
CREATE (intent)-[:RECEIPTED]->(receipt)
RETURN receipt.id AS receipt_id,
       receipt.status AS status,
       receipt.external_id AS external_id,
       receipt.at AS at
"""


def propose_intent(
    conn,
    *,
    payee_handle: str,
    amount: float,
    currency: str = "USD",
    policy_id: str = DEFAULT_POLICY_ID,
    agent_id: str = DEFAULT_AGENT_ID,
    rail_id: str = DEFAULT_RAIL_ID,
    summary: str | None = None,
) -> dict:
    """Create a pending Intent and the Task/Quote path that led to it."""
    handle = payee_handle.strip()
    if not handle:
        raise ValueError("payee_handle is required")
    value = float(amount)
    if value <= 0:
        raise ValueError("amount must be greater than 0")
    currency = currency.strip().upper() or "USD"
    at = utc_now()
    intent_id = new_id("i")
    params = {
        "handle": handle,
        "payee_id": new_id("payee"),
        "policy_id": policy_id,
        "agent_id": agent_id,
        "rail_id": rail_id,
        "task_id": new_id("t"),
        "quote_id": new_id("q"),
        "intent_id": intent_id,
        "summary": summary or f"Payout to {handle}",
        "amount": value,
        "currency": currency,
        "at": at,
    }
    row = conn.execute(PROPOSE_CYPHER, params).fetchone()
    if row is None:
        raise RuntimeError(
            "failed to propose intent (policy, agent, or rail missing from the store)"
        )
    conn.commit()
    return dict(row)


def judge_intent(conn, intent_id: str, *, tolerance: float = DEFAULT_TOLERANCE) -> dict:
    """Query precedents and the governing policy and return a recommendation."""
    return explain_intent(conn, intent_id, tolerance=tolerance)


def _decision_reason(judgment: dict, outcome: str, actor_name: str) -> str:
    rec = judgment["recommendation"]
    cited = ", ".join(
        f"{row['past_intent_id']}/{row['decision_id']}"
        for row in judgment["precedents"]
    ) or "none"
    return (
        f"human {outcome} by {actor_name} "
        f"(agent recommended {rec}; precedents: {cited})"
    )


def apply_decision(
    conn,
    intent_id: str,
    outcome: str,
    *,
    judgment: dict | None = None,
    actor_id: str = DEFAULT_APPROVER_ID,
    actor_name: str = DEFAULT_APPROVER_NAME,
    tolerance: float = DEFAULT_TOLERANCE,
) -> dict:
    """Record a human Decision, and a mock Receipt when the outcome is approve."""
    if outcome not in {"approve", "deny"}:
        raise ValueError("outcome must be 'approve' or 'deny'")
    judgment = judgment or explain_intent(conn, intent_id, tolerance=tolerance)
    if judgment["intent_id"] != intent_id:
        raise RuntimeError("judgment does not match intent_id")
    decision_id = new_id("d")
    at = utc_now()
    applied = conn.execute(
        APPLY_DECISION_CYPHER,
        {
            "intent_id": intent_id,
            "approver_id": actor_id,
            "approver_name": actor_name,
            "decision_id": decision_id,
            "outcome": outcome,
            "reason": _decision_reason(judgment, outcome, actor_name),
            "at": at,
        },
    ).fetchone()
    if applied is None:
        raise RuntimeError(
            f"cannot decide intent {intent_id!r}: missing or not pending"
        )
    for row in judgment["precedents"]:
        conn.execute(
            CITE_CYPHER,
            {"decision_id": decision_id, "past_id": row["past_intent_id"]},
        )
    receipt = None
    if outcome == "approve":
        payout = execute_payout(
            intent_id=intent_id,
            amount=judgment["amount"],
            currency=judgment["currency"],
        )
        receipt_row = conn.execute(
            RECEIPT_CYPHER,
            {
                "intent_id": intent_id,
                "receipt_id": new_id("r"),
                "status": payout["status"],
                "at": payout["at"],
                "external_id": payout["external_id"],
            },
        ).fetchone()
        receipt = dict(receipt_row)
        receipt["rail"] = payout["rail"]
    conn.commit()
    return {
        "intent_id": intent_id,
        "outcome": outcome,
        "decision_id": dict(applied)["decision_id"],
        "status": dict(applied)["status"],
        "recommendation": judgment["recommendation"],
        "explanation": judgment["explanation"],
        "policy": judgment.get("policy"),
        "precedents": judgment["precedents"],
        "receipt": receipt,
        "actor_name": actor_name,
    }


def run_cycle(
    conn,
    *,
    payee_handle: str,
    amount: float,
    currency: str = "USD",
    decision: str | None = None,
    actor_id: str = DEFAULT_APPROVER_ID,
    actor_name: str = DEFAULT_APPROVER_NAME,
    tolerance: float = DEFAULT_TOLERANCE,
    policy_id: str = DEFAULT_POLICY_ID,
    summary: str | None = None,
) -> dict:
    """Propose, judge, and optionally apply a human decision in one call."""
    proposed = propose_intent(
        conn,
        payee_handle=payee_handle,
        amount=amount,
        currency=currency,
        policy_id=policy_id,
        summary=summary,
    )
    judgment = judge_intent(conn, proposed["intent_id"], tolerance=tolerance)
    result = {
        "proposed": proposed,
        "judgment": judgment,
        "applied": None,
        "awaiting_human": decision is None,
    }
    if decision is not None:
        result["applied"] = apply_decision(
            conn,
            proposed["intent_id"],
            decision,
            judgment=judgment,
            actor_id=actor_id,
            actor_name=actor_name,
            tolerance=tolerance,
        )
        result["awaiting_human"] = False
    return result
