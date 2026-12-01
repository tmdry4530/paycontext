"""Mock payment rail. No network, no accounts, no external APIs."""

from __future__ import annotations

from paycontext.ids import new_id, utc_now


def execute_payout(*, intent_id: str, amount, currency: str) -> dict:
    """Pretend to pay and return a succeeded receipt payload."""
    return {
        "rail": "mock",
        "external_id": new_id("mock"),
        "status": "succeeded",
        "amount": amount,
        "currency": currency,
        "intent_id": intent_id,
        "at": utc_now(),
    }
