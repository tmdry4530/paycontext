# PayContext demo script (English, 1–2 minutes)

Spoken / subtitle narration only. There is no voice track and no paid text-to-speech.
Timings match `paycontext.srt` and `build-demo.py`. On-screen commands use a
relative prompt (`paycontext $`) and never show machine-absolute paths.

## 0:00–0:08 — Title

PayContext. An agent that will not pay until it can show, in a Relate graph,
which similar payouts, policies, and human decisions led it there.

## 0:08–0:18 — Setup

This is a local demo on a mock payment rail. Payees are fictional. No payment
accounts, no API keys, and nothing is deployed.

## 0:18–0:48 — First payout

We reset a working copy of the seed graph, then the agent proposes a
forty-two dollar payout to a new payee, acme-learn.

The graph has no prior decision on a similar path, so the agent recommends
review. A human approves. The mock rail writes a receipt back into the graph.

## 0:48–1:15 — The graph learns

Now a second, similar payout: forty-five dollars to the same payee.

This time the agent recommends approve. It cites the path through the first
intent, the shared payee, and the decision we just recorded. The graph has
learned.

## 1:15–1:40 — Local web view

The same precedent path is drawn on a local page, served on localhost only.
Judges can follow the relationships without a hosted deployment.

## 1:40–1:48 — Close

PayContext keeps those decisions in a Relate file you can inspect. Thank you.
