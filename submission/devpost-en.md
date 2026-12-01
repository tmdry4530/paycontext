# PayContext — Devpost draft (English)

This is a **draft** of the Devpost submission text. It is not submitted.
Do not publish this project, open a Devpost entry, or upload the demo
video until the user does those steps themselves.

## User-only fields (do not fill in this tree)

- **Demo video URL:** TODO — the user uploads the local recording. The file is built at `docs/demo/paycontext-demo.mp4` (gitignored, not in git). Do not treat a private or local path as the public URL.
- **GitHub repository URL:** TODO — the user creates and publishes the public repository. This working tree has no remotes.

## Title

PayContext

## Tagline

An agent that will not pay until it can show, in a Relate graph, which similar payouts, policies, and human decisions led it there.

## Inspiration

Agent payouts are easy to propose and hard to justify. A reviewer should be able to follow a path: who proposed the payment, which policy governed it, whether a similar payout to the same payee was already approved or denied, and whether a receipt exists. We wanted that trail to live in an embedded graph the process can query and update, without a hosted database or a sign-up.

The domain (a payment intent, a policy, a human decision, and a receipt on a mock rail) is a conceptual reuse of the already public agent-pay demo. **No files were copied** from agent-pay or any other prior repository. The original agent-pay tree was not modified. The graph, seed, Cypher precedent query, write-back loop, and demos in this repository are new work.

## What it does

PayContext is a local payout agent with a Relate graph as its memory.

1. The agent proposes a new `Intent` (payee, amount, currency, policy).
2. It queries the graph for similar decided intents: same payee, same currency, same policy, amount within 25%, and a `DECIDED_IN` `Decision`.
3. It recommends **deny** if any similar path was denied, else **approve** if any was approved, else **review**.
4. A human confirms. On approve, a **mock** payment rail writes a `Receipt`. The `Decision` (and receipt) is stored in the same `.rl` file, with `CITED` edges back to the precedents that were used.
5. A second, similar intent can then follow that new path — the graph has learned.

The CLI draws the path as ASCII. A localhost-only page draws the same path as SVG. Nothing is deployed. Demo payees are fictional. There are no payment accounts and no API keys.

## How we built it (Relate usage)

- **Product:** Relate by Neo4j, version 1.5.0, as the official Python package `relate-db==1.5.0` (import name `relate`). Embedded, no server, no cloud account.
- **Store mode:** a single file. The committed seed is `demo/store.rl`. Demo and loop writes go to a gitignored working copy, `demo/work/store.rl`, reset from the seed. Judges can reopen the committed file read-only after the process exits.
- **Model:** nodes `Agent`, `Task`, `Quote`, `Intent`, `Policy`, `RiskSignal`, `Decision`, `Approver`, `Payee`, `Rail`, `Receipt`. Relationships `PROPOSED`, `QUOTED`, `BECAME`, `GOVERNED_BY`, `HAS_SIGNAL`, `DECIDED_IN`, `BY`, `PAYS`, `VIA`, `RECEIPTED`, and `CITED`.
- **Query:** similarity is a Cypher path, not a pre-written `SIMILAR_TO` edge. The default explainer is deterministic (no LLM).
- **Write-back:** after a human decision, the same store gains a `Decision`, optional `Receipt`, and `CITED` links, so the next query can see them.
- **Optional MCP:** the official Relate CLI, installed only to `$HOME/.local/bin` after verifying the official `install.sh` against the published GitHub v1.5.0 copy and the Ed25519-signed `SHA256SUMS`. Then `relate serve --mcp stdio --database <working-copy> --read-only` exposes `read_cypher` and `get_schema`. The CLI binary is not in this repository. Tests spawn stdio, initialize, list tools, and run one query, or skip cleanly if the binary is absent.

The local demo video is built with free tools only (Playwright, system Chrome, ffmpeg) and burned-in English subtitles. There is no voice track and no paid text-to-speech.

## Challenges we ran into

- The Python package is enough for seed, loop, and tests, but MCP needs the official CLI. We did not ship a binary in the repo. The install script itself is not listed in `SHA256SUMS`, so we verified it was byte-identical to the official v1.5.0 GitHub release asset, checked the published signing key and fingerprint, verified the signed sums, then installed only into `$HOME/.local/bin` with no sudo.
- The committed seed must stay a stable artifact. Demo commands refuse to write `demo/store.rl` and use a working copy instead.
- We wanted a 1–2 minute English demo without paid narration, so the recording is silent with burned-in subtitles and a reproducible local build script.

## Accomplishments that we're proud of

- The core demo moment: a first payout to a new payee is recommended **review**; after a human approves and the mock rail writes a receipt, a second similar payout is recommended **approve** and cites the Decision just recorded.
- A path a reviewer can actually follow, in the `.rl` file, in the CLI, and on a localhost page.
- A verified, optional MCP stdio path against a store copy, with tests that skip cleanly when the CLI is not installed.
- A fully local stack: no sign-up, no API keys, no hosted database.

## What's next

- Keep the rail a mock unless a later, user-approved phase adds a real one.
- Public GitHub repository (with the `relate` topic) and the Devpost entry — both are user actions, not done in this draft.
- If judges want a hosted video, the user can upload the local mp4; this tree does not publish it.

## Tools and AI disclosure

- Graph engine: Relate 1.5.0 via `relate-db` (embedded). The optional official Relate CLI is used only for MCP.
- Language: Python. Tests: pytest.
- Demo video build (optional): Playwright, a local Chrome or Chromium, and ffmpeg. No paid TTS, no voice.
- LLM: not used for the default explainer, tests, or demo. An optional `omp` path exists in the repo notes and is off by default.
- Coding assistants may have been used to draft files; the authors remain responsible for the result.

## Disclosure: prior work and contest-period range

Official rules allow reuse of earlier work if it is disclosed, and only contest-period work is judged.

- **Files copied from agent-pay or any other prior repository: none.**
- Conceptual reuse only: payment intent, policy, decision, receipt, and a mock rail, as used in the already public agent-pay demo at https://agent-pay.chamdom.dev.
- This repository is a **new** project. Work here started after 11 November 2026.

**Contest-period commit range:** from the first commit `4ed3b5b4935f092b268838a59d649f65bcc4542b` (2026-12-02 01:27 KST / 2026-12-01 08:27 PST) through **HEAD of `main` at submission**. Refresh the tip SHA when the public repository is published. A snapshot after the pre-public checks is recorded in `submission/pre-public.md`.

Only commits in that range are offered for judging.
