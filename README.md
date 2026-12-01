# PayContext

One-line pitch: an agent that will not pay until it can show, in a Relate graph, which similar payouts, policies, and human decisions led it there.

This repository is the Relate by Neo4j Hackathon entry (schema, seed store, a deterministic precedent explanation, and an agent payout loop that writes decisions back into the graph). It is a **new** project. Work here started after 11 November 2026. Only contest-period work is offered for judging.

## Use case

Agent payouts need an audit trail that a reviewer can follow: who proposed the payment, which policy governed it, whether a similar payout to the same payee was already denied or approved, and whether a receipt exists. PayContext stores those facts in an embedded Relate graph and answers a new intent with a citeable graph path.

The default payment rail is a **mock** only. No PayPal, NEAR, or other live rails are called. Demo payees and names are fictional.

## How it uses Relate

- Mode: single file (`demo/store.rl`)
- Why this mode: the official submission checklist asks for a persistent store judges can inspect after the process exits. A single `.rl` file is one committed artifact and reopens read-only in a new process.
- What the graph models:
  - Nodes: `Agent`, `Task`, `Quote`, `Intent`, `Policy`, `RiskSignal`, `Decision`, `Approver`, `Payee`, `Rail`, `Receipt`
  - Relationships: `PROPOSED`, `QUOTED`, `BECAME`, `GOVERNED_BY`, `HAS_SIGNAL`, `DECIDED_IN`, `BY`, `PAYS`, `VIA`, `RECEIPTED`

Similarity for a new `Intent` is a path, not a pre-written `SIMILAR_TO` edge: the new intent and a past intent both `PAYS` the same `Payee`, share `currency` and `Policy`, have amounts within 25%, and the past intent has a `DECIDED_IN` `Decision`. Recommendation: any similar `deny` wins; else any `approve`; else `review`.

The default explainer is deterministic (no LLM). An optional `omp` path (`env -u OPENAI_API_KEY omp -p --no-session`) is **off** and is not used in milestone 1.

## Relate version and install method

- Package: `relate-db==1.5.0` on PyPI (import name: `relate`)
- Confirmed official before install: the [Relate install guide](https://relatedb.ai/docs/get-started/install/) names `pip install relate-db`; the PyPI project links [github.com/relatedb/relate](https://github.com/relatedb/relate); the wheel used is the manylinux x86_64 abi3 build of 1.5.0.
- Install method: a project virtualenv, then `pip install -r requirements-dev.txt` (which pins `relate-db==1.5.0`). The official `install.sh` CLI was **not** used.
- Runtime check: `import relate; relate.__version__` is `1.5.0`. `CALL dbms.components()` reports a component named `Relate` with version `1.5.0`.

Python 3.9+ is required by the client. Milestone 1 was exercised on Python 3.13.

## Setup and run

From the repository root (requires Python 3.9+ and a network path to PyPI the first time):

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -c "import relate; print(relate.__version__)"
.venv/bin/python -m pytest
.venv/bin/python scripts/reset.py
.venv/bin/python scripts/loop.py propose --payee acme-learn --amount 42 --approve
.venv/bin/python scripts/loop.py propose --payee acme-learn --amount 45
.venv/bin/python scripts/explain.py i-pending-blocked --database demo/work/store.rl
```

`scripts/reset.py` copies the committed snapshot `demo/store.rl` into the gitignored working copy `demo/work/store.rl`. Demo and loop commands refuse to write the committed file. `scripts/seed.py` is only for regenerating the committed snapshot (it replaces `demo/store.rl`); a fresh checkout already contains that file and does not need to reseed before tests.

The first `loop.py propose --approve` above starts from a payee with no prior Decision, so the agent recommends **review**, the human flag records **approve**, and the mock rail writes a Receipt. The second propose to the same payee should then recommend **approve**, citing the Decision just written — the graph has learned.

The CLI prints an ASCII drawing of that precedent path. For a local page with the same path as SVG (localhost only, nothing is deployed):

```bash
.venv/bin/python scripts/reset.py
.venv/bin/python scripts/web.py
```

Then open http://127.0.0.1:8765/ in a browser on the same machine. The server binds only to 127.0.0.1. Use the "Reset working copy" button or `scripts/reset.py` to start over. Ctrl-C stops the server.

Expected CLI explanations for the three pending demo intents:

- `i-pending-blocked` (75.00 USD to `acme-blocked`) → **deny**, citing `i-100` / `d-100`
- `i-pending-ok` (55.00 USD to `acme-ok`) → **approve**, citing `i-200` / `d-200`
- `i-pending-new` (40.00 USD to `acme-new`) → **review**, no prior decision path

Add `--json` to print the structured result.

## Agent loop

The agent proposes a new `Intent`, queries graph precedents plus the governing `Policy`, and recommends approve, deny, or review. A human confirms with `--approve` or `--deny` (or an interactive prompt when stdin is a TTY). On approve, a **mock** rail records a `Receipt`. The `Decision` (and receipt, if any) is written back into the same store, so the next similar intent can cite it.

```bash
.venv/bin/python scripts/reset.py
.venv/bin/python scripts/loop.py propose --payee acme-learn --amount 42 --approve
.venv/bin/python scripts/loop.py propose --payee acme-learn --amount 45 --json
```

`--deny` records a Decision without calling the rail. Passing neither flag prints the recommendation and, if stdin is not a TTY, exits with status 2 without writing a Decision.

## Where the data lives

- `demo/store.rl` — committed seed snapshot judges can inspect. Do not point demo/loop writes at this file.
- `demo/work/store.rl` — working copy, gitignored, created or refreshed by `scripts/reset.py`.

Inspect a store with the Python client (see the commands above) or, if you have the Relate CLI, `relate --database demo/store.rl --read-only --mode table` and a `MATCH` statement.

The seed graph is fictional. Do not load production, regulated, or personal data into it.

## Disclosure: prior work

Official rules allow reuse of earlier code if it is disclosed, and only contest-period work is judged.

**Files copied from agent-pay or any other prior repository: none.** No source file was copied into this tree. The original agent-pay tree was not modified.

Conceptual reuse (rewritten in new Python, not copied):

- Domain names and the mock-rail idea: `PaymentIntent`, `Policy`, `Decision`, `Receipt`, and a mock payment rail, as used in the already public agent-pay demo ([agent-pay.chamdom.dev](https://agent-pay.chamdom.dev)).
- The graph, seed, Cypher precedent query, and deterministic explainer are new work in this repository.

## Tools and AI

- Graph engine: Relate 1.5.0 via `relate-db` (embedded, no server, no cloud account).
- Language: Python.
- Tests: pytest.
- LLM: not used for the default explainer or for milestone 1 tests.
- Coding assistants may have been used to draft files; the authors remain responsible for the result.

## License

MIT (see `LICENSE`). Relate itself is Apache-2.0 and is used as a dependency, not vendored here.
