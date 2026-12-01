"""Deterministic, no-LLM precedent explainer over the PayContext graph."""

from __future__ import annotations

from paycontext.seed import DEFAULT_TOLERANCE

INTENT_QUERY = """
MATCH (new:Intent {id: $intent_id})-[:PAYS]->(payee:Payee)
MATCH (new)-[:GOVERNED_BY]->(policy:Policy)
RETURN new.id AS intent_id,
       new.amount AS amount,
       new.currency AS currency,
       new.status AS status,
       payee.handle AS payee_handle,
       policy.id AS policy_id,
       policy.name AS policy_name,
       policy.version AS policy_version,
       policy.summary AS policy_summary
"""

PRECEDENT_QUERY = """
MATCH (new:Intent {id: $intent_id})-[:PAYS]->(payee:Payee)
MATCH (new)-[:GOVERNED_BY]->(policy:Policy)
MATCH (past:Intent)-[:PAYS]->(payee)
WHERE past.id <> new.id
  AND past.currency = new.currency
  AND past.amount >= new.amount * (1.0 - $tolerance)
  AND past.amount <= new.amount * (1.0 + $tolerance)
MATCH (past)-[:GOVERNED_BY]->(policy)
MATCH (past)-[:DECIDED_IN]->(decision:Decision)
OPTIONAL MATCH (decision)-[:BY]->(approver:Approver)
OPTIONAL MATCH (past)-[:RECEIPTED]->(receipt:Receipt)
RETURN past.id AS past_intent_id,
       past.amount AS past_amount,
       past.currency AS currency,
       payee.handle AS payee_handle,
       policy.id AS policy_id,
       decision.id AS decision_id,
       decision.outcome AS outcome,
       decision.reason AS decision_reason,
       decision.at AS decision_at,
       approver.name AS approver_name,
       receipt.id AS receipt_id,
       receipt.status AS receipt_status
ORDER BY decision.at, past.id
"""


def format_amount(amount) -> str:
    return f"{float(amount):.2f}"


def recommendation_from_outcomes(outcomes: list[str]) -> str:
    """Deny wins over approve; no decided precedents means review."""
    if any(outcome == "deny" for outcome in outcomes):
        return "deny"
    if any(outcome == "approve" for outcome in outcomes):
        return "approve"
    return "review"


def path_summary(intent_id: str, row: dict) -> str:
    return (
        f"(Intent {intent_id})-[:PAYS]->(Payee {row['payee_handle']})"
        f"<-[:PAYS]-(Intent {row['past_intent_id']})"
        f"-[:DECIDED_IN]->(Decision {row['decision_id']} "
        f"{{outcome: {row['outcome']}}})"
    )


def render_explanation(
    intent: dict,
    precedents: list[dict],
    recommendation: str,
    tolerance: float,
) -> str:
    header = (
        f"Recommend {recommendation} for intent {intent['intent_id']} "
        f"({format_amount(intent['amount'])} {intent['currency']} to "
        f"{intent['payee_handle']} under policy {intent['policy_id']})."
    )
    window = (
        f"Found {len(precedents)} similar decided intent(s) "
        f"(same payee, same currency, same policy, amount within "
        f"{int(tolerance * 100)}%)."
    )
    if not precedents:
        return (
            f"{header}\n{window}\n"
            "No graph path to a prior Decision was found, so the case goes to review."
        )
    lines = [header, window]
    for row in precedents:
        actor = row.get("approver_name") or "unknown"
        lines.append(
            f"Cited path: {path_summary(intent['intent_id'], row)}."
        )
        lines.append(
            f"Prior decision {row['decision_id']}: {row['outcome']} by {actor}"
            f" — {row['decision_reason']}."
        )
    return "\n".join(lines)



def policy_notes(intent: dict, recommendation: str) -> list[str]:
    """Short deterministic notes about the governing policy (no LLM)."""
    notes = []
    name = intent.get("policy_name") or intent.get("policy_id")
    version = intent.get("policy_version")
    label = f"{name} v{version}" if version is not None else str(name)
    notes.append(f"Governing policy: {label} ({intent['policy_id']}).")
    summary = intent.get("policy_summary")
    if summary:
        notes.append(str(summary))
    notes.append(
        f"Recommendation {recommendation} uses this policy together with "
        "precedent paths in the graph."
    )
    return notes


def explain_intent(conn, intent_id: str, *, tolerance: float = DEFAULT_TOLERANCE) -> dict:
    """Return a recommendation and explanation for `intent_id`.

    The default explainer is deterministic and does not call an LLM.
    Similarity is a graph path: the new Intent and a past Intent both
    `PAYS` the same Payee, share currency and Policy, have amounts within
    `tolerance`, and the past Intent has a `DECIDED_IN` Decision.
    """
    intent_row = conn.execute(INTENT_QUERY, {"intent_id": intent_id}).fetchone()
    if intent_row is None:
        raise KeyError(f"no Intent with id {intent_id!r} (or it lacks PAYS/GOVERNED_BY)")
    intent = dict(intent_row)

    precedent_rows = [
        dict(row)
        for row in conn.execute(
            PRECEDENT_QUERY,
            {"intent_id": intent_id, "tolerance": float(tolerance)},
        ).fetchall()
    ]
    recommendation = recommendation_from_outcomes(
        [row["outcome"] for row in precedent_rows]
    )
    explanation = render_explanation(intent, precedent_rows, recommendation, tolerance)
    policy = {
        "id": intent["policy_id"],
        "name": intent.get("policy_name"),
        "version": intent.get("policy_version"),
        "summary": intent.get("policy_summary"),
        "notes": policy_notes(intent, recommendation),
    }
    return {
        "intent_id": intent["intent_id"],
        "amount": intent["amount"],
        "currency": intent["currency"],
        "status": intent.get("status"),
        "payee_handle": intent["payee_handle"],
        "policy_id": intent["policy_id"],
        "policy": policy,
        "recommendation": recommendation,
        "tolerance": float(tolerance),
        "precedents": precedent_rows,
        "explanation": explanation,
    }
