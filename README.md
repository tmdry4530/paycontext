# PayContext

One-line pitch: an agent that will not pay until it can show, in a Relate graph, which similar payouts, policies, and human decisions led it there.

![Local demo: a second similar payout recommends approve and cites the prior Decision in a Relate graph](docs/demo/preview.png)

The screenshot is from the localhost demo page (nothing is deployed). A 1–2 minute silent recording with English subtitles can be built locally with `python docs/demo/build-demo.py`; the mp4 is gitignored and is not committed.

### Quick start

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest
.venv/bin/python scripts/reset.py
.venv/bin/python scripts/web.py
```

Then open http://127.0.0.1:8765/ in a browser on the same machine. Full commands, including the "graph learns" CLI loop, are under [Setup and run](#setup-and-run).

This repository is the Relate by Neo4j Hackathon entry (schema, seed store, a deterministic precedent explanation, and an agent payout loop that writes decisions back into the graph). It is a **new** project. Work here started after 11 November 2026. Only contest-period work is offered for judging.

## Use case

Agent payouts need an audit trail that a reviewer can follow: who proposed the payment, which policy governed it, whether a similar payout to the same payee was already denied or approved, and whether a receipt exists. PayContext stores those facts in an embedded Relate graph and answers a new intent with a citeable graph path.

The default payment rail is a **mock** only. No PayPal, NEAR, or other live rails are called. Demo payees and names are fictional.

## How it uses Relate

- Mode: single file (`demo/store.rl`)
- Why this mode: the official submission checklist asks for a persistent store judges can inspect after the process exits. A single `.rl` file is one committed artifact and reopens read-only in a new process.
- What the graph models:
  - Nodes: `Agent`, `Task`, `Quote`, `Intent`, `Policy`, `RiskSignal`, `Decision`, `Approver`, `Payee`, `Rail`, `Receipt`
  - Relationships: `PROPOSED`, `QUOTED`, `BECAME`, `GOVERNED_BY`, `HAS_SIGNAL`, `DECIDED_IN`, `BY`, `PAYS`, `VIA`, `RECEIPTED`, and `CITED` (written when a new Decision points at the precedents it used)

Similarity for a new `Intent` is a path, not a pre-written `SIMILAR_TO` edge: the new intent and a past intent both `PAYS` the same `Payee`, share `currency` and `Policy`, have amounts within 25%, and the past intent has a `DECIDED_IN` `Decision`. Recommendation: any similar `deny` wins; else any `approve`; else `review`.

The default explainer is deterministic (no LLM). An optional `omp` path (`env -u OPENAI_API_KEY omp -p --no-session`) is **off** and is not used by the default explainer, tests, or demo.

## Relate version and install method

- Package: `relate-db==1.5.0` on PyPI (import name: `relate`)
- Confirmed official before install: the [Relate install guide](https://relatedb.ai/docs/get-started/install/) names `pip install relate-db`; the PyPI project links [github.com/relatedb/relate](https://github.com/relatedb/relate); the wheel used is the manylinux x86_64 abi3 build of 1.5.0.
- Install method (library): a project virtualenv, then `pip install -r requirements-dev.txt` (which pins `relate-db==1.5.0`). This is enough to run tests and the demo.
- Install method (optional CLI, for MCP): the official `install.sh`, after the checks in `docs/mcp/install-verification.md`. The script installs only to `$HOME/.local/bin`. The binary is not committed.
- Runtime check: `import relate; relate.__version__` is `1.5.0`. `CALL dbms.components()` reports a component named `Relate` with version `1.5.0`.

Python 3.9+ is required by the client. This tree was exercised on Python 3.13.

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

## MCP (optional)

Another agent can query the same graph over MCP. This needs the official
Relate CLI (`relate --version` should print `Relate v1.5.0`), installed to
`$HOME/.local/bin` with the verified `install.sh` procedure in
`docs/mcp/install-verification.md`. The binary is not part of this
repository. Tests that talk to MCP skip cleanly if the CLI is absent.

After `scripts/reset.py`:

```bash
export PATH="$HOME/.local/bin:$PATH"
relate serve --mcp stdio --database demo/work/store.rl --read-only
```

The server speaks newline-delimited JSON-RPC on stdin/stdout. Opened
`--read-only`, it lists `read_cypher` and `get_schema` only. Point the MCP
host at a **copy** of the store (the working copy is fine); do not use the
committed `demo/store.rl` as a writable target.

## Clean checkout


From a fresh copy of this repository (no existing `.venv`, no `demo/work/`):

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -c "import relate; print(relate.__version__)"
.venv/bin/python -m pytest
```

Tests use the committed `demo/store.rl` and temporary stores. They do not require `scripts/seed.py` or `scripts/reset.py`. After tests, the demo path is:

```bash
.venv/bin/python scripts/reset.py
.venv/bin/python scripts/loop.py propose --payee acme-learn --amount 42 --approve
.venv/bin/python scripts/loop.py propose --payee acme-learn --amount 45
.venv/bin/python scripts/web.py
```

Reseed the committed snapshot only when the seed graph itself changes:

```bash
.venv/bin/python scripts/seed.py
```

## Judging criteria

Mapping to the official Relate by Neo4j Hackathon criteria (100 points; official rules §5 and the contest overview):

| Criterion | Points | How this project addresses it |
|---|---|---|
| Relate and connected context | 30 | The recommendation is a graph path: a new `Intent` and a past `Intent` both `PAYS` the same `Payee`, share a `Policy`, and the past intent has a `DECIDED_IN` `Decision`. Judges can inspect the committed `demo/store.rl`, and the CLI/local page draw that path (ASCII and SVG). After a human decision, `CITED` edges and a `Receipt` are written so the next judgment can follow the new path. |
| Functionality and completeness | 25 | Seeded deny/approve/review cases, a full propose → judge → `--approve`/`--deny` → mock rail → write-back loop, and a test that a second similar intent changes recommendation after the first Decision is stored. Local demo page and reset/work-copy guards are covered by tests. |
| Usefulness | 20 | An agent payout reviewer can see *why* a similar payment was approved or denied, and the graph updates so later intents reuse that decision. The rail is a mock so the audit path can be demonstrated without payment accounts. |
| Documentation and reproducibility | 15 | This README lists install, reset, demo, web, and clean-checkout commands. `relate-db==1.5.0` is pinned. `python -m pytest` is expected to pass on a fresh checkout without reseeding. |
| Creativity | 10 | Relate is used as a learning memory for payout decisions, not only as a static knowledge graph: the demo's core moment is the path changing after write-back. |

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
- LLM: not used for the default explainer, tests, or demo.
- Coding assistants may have been used to draft files; the authors remain responsible for the result.

## License

MIT (see `LICENSE`). Please confirm this license before a public release. Relate itself is Apache-2.0 and is used as a dependency, not vendored here.
