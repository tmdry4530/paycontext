"""Build the milestone-1 demo graph and write it to a Relate store."""

from __future__ import annotations

from pathlib import Path

from paycontext.store import PathLike, connect_store

# Relative default used by the seed script (resolved from the repo root).
DEFAULT_RELATIVE_STORE = Path("demo") / "store.rl"

# Same payee, same currency, same policy, amount within this fraction.
DEFAULT_TOLERANCE = 0.25

# Fictional demo identifiers only. No real payees or personal data.
SEED_INTENTS = {
    "i-100": {
        "role": "precedent",
        "amount": 80.0,
        "currency": "USD",
        "payee": "acme-blocked",
        "expected": "deny",
    },
    "i-200": {
        "role": "precedent",
        "amount": 50.0,
        "currency": "USD",
        "payee": "acme-ok",
        "expected": "approve",
    },
    "i-pending-blocked": {
        "role": "pending",
        "amount": 75.0,
        "currency": "USD",
        "payee": "acme-blocked",
        "expected": "deny",
    },
    "i-pending-ok": {
        "role": "pending",
        "amount": 55.0,
        "currency": "USD",
        "payee": "acme-ok",
        "expected": "approve",
    },
    "i-pending-new": {
        "role": "pending",
        "amount": 40.0,
        "currency": "USD",
        "payee": "acme-new",
        "expected": "review",
    },
}


SCHEMA_CYPHER = """
CREATE (policy:Policy {
    id: 'p-standard',
    name: 'standard-payout',
    version: 1,
    summary: 'Mock-rail payouts. Blocked payees stay denied; similar amounts share a precedent window.'
}),
(rail:Rail {id: 'rail-mock', name: 'mock'}),
(agent:Agent {id: 'agent-payer', name: 'paycontext-demo-agent'}),
(human:Approver {id: 'human-sam', kind: 'human', name: 'Sam'}),
(payeeBlocked:Payee {id: 'payee-blocked', handle: 'acme-blocked', rail: 'mock'}),
(payeeOk:Payee {id: 'payee-ok', handle: 'acme-ok', rail: 'mock'}),
(payeeNew:Payee {id: 'payee-new', handle: 'acme-new', rail: 'mock'}),

(t100:Task {id: 't-100', summary: 'Payout to acme-blocked', at: '2026-11-20T10:00:00Z'}),
(q100:Quote {id: 'q-100', amount: 80.0, currency: 'USD', at: '2026-11-20T10:00:00Z'}),
(i100:Intent {id: 'i-100', status: 'decided', amount: 80.0, currency: 'USD', at: '2026-11-20T10:00:00Z'}),
(sig100:RiskSignal {id: 'sig-100', type: 'block_list', severity: 'high', note: 'Payee listed as blocked in the demo seed'}),
(d100:Decision {id: 'd-100', outcome: 'deny', reason: 'payee is on the demo block list', at: '2026-11-20T10:05:00Z'}),

(t200:Task {id: 't-200', summary: 'Payout to acme-ok', at: '2026-11-21T10:00:00Z'}),
(q200:Quote {id: 'q-200', amount: 50.0, currency: 'USD', at: '2026-11-21T10:00:00Z'}),
(i200:Intent {id: 'i-200', status: 'decided', amount: 50.0, currency: 'USD', at: '2026-11-21T10:00:00Z'}),
(d200:Decision {id: 'd-200', outcome: 'approve', reason: 'payee allowed; amount within policy', at: '2026-11-21T10:05:00Z'}),
(r200:Receipt {id: 'r-200', status: 'succeeded', at: '2026-11-21T10:06:00Z'}),

(tPendB:Task {id: 't-pending-blocked', summary: 'New payout to acme-blocked', at: '2026-12-01T09:00:00Z'}),
(qPendB:Quote {id: 'q-pending-blocked', amount: 75.0, currency: 'USD', at: '2026-12-01T09:00:00Z'}),
(iPendB:Intent {id: 'i-pending-blocked', status: 'pending', amount: 75.0, currency: 'USD', at: '2026-12-01T09:00:00Z'}),

(tPendOk:Task {id: 't-pending-ok', summary: 'New payout to acme-ok', at: '2026-12-01T09:10:00Z'}),
(qPendOk:Quote {id: 'q-pending-ok', amount: 55.0, currency: 'USD', at: '2026-12-01T09:10:00Z'}),
(iPendOk:Intent {id: 'i-pending-ok', status: 'pending', amount: 55.0, currency: 'USD', at: '2026-12-01T09:10:00Z'}),

(tPendNew:Task {id: 't-pending-new', summary: 'New payout to acme-new', at: '2026-12-01T09:20:00Z'}),
(qPendNew:Quote {id: 'q-pending-new', amount: 40.0, currency: 'USD', at: '2026-12-01T09:20:00Z'}),
(iPendNew:Intent {id: 'i-pending-new', status: 'pending', amount: 40.0, currency: 'USD', at: '2026-12-01T09:20:00Z'}),

(agent)-[:PROPOSED]->(t100),
(t100)-[:QUOTED]->(q100)-[:BECAME]->(i100),
(i100)-[:GOVERNED_BY]->(policy),
(i100)-[:HAS_SIGNAL]->(sig100),
(i100)-[:DECIDED_IN]->(d100)-[:BY]->(human),
(i100)-[:PAYS]->(payeeBlocked),
(i100)-[:VIA]->(rail),

(agent)-[:PROPOSED]->(t200),
(t200)-[:QUOTED]->(q200)-[:BECAME]->(i200),
(i200)-[:GOVERNED_BY]->(policy),
(i200)-[:DECIDED_IN]->(d200)-[:BY]->(human),
(i200)-[:PAYS]->(payeeOk),
(i200)-[:VIA]->(rail),
(i200)-[:RECEIPTED]->(r200),

(agent)-[:PROPOSED]->(tPendB),
(tPendB)-[:QUOTED]->(qPendB)-[:BECAME]->(iPendB),
(iPendB)-[:GOVERNED_BY]->(policy),
(iPendB)-[:PAYS]->(payeeBlocked),
(iPendB)-[:VIA]->(rail),

(agent)-[:PROPOSED]->(tPendOk),
(tPendOk)-[:QUOTED]->(qPendOk)-[:BECAME]->(iPendOk),
(iPendOk)-[:GOVERNED_BY]->(policy),
(iPendOk)-[:PAYS]->(payeeOk),
(iPendOk)-[:VIA]->(rail),

(agent)-[:PROPOSED]->(tPendNew),
(tPendNew)-[:QUOTED]->(qPendNew)-[:BECAME]->(iPendNew),
(iPendNew)-[:GOVERNED_BY]->(policy),
(iPendNew)-[:PAYS]->(payeeNew),
(iPendNew)-[:VIA]->(rail)
"""


def seed_store(path: PathLike, *, fresh: bool = True) -> Path:
    """Write the demo graph into `path` and return that path.

    `fresh=True` (the default) replaces any existing file so regeneration is
    idempotent.
    """
    target = Path(path)
    conn = connect_store(target, fresh=fresh)
    try:
        conn.execute(SCHEMA_CYPHER)
        conn.commit()
    finally:
        conn.close()
    return target
