"""ASCII/SVG path rendering and the localhost-only demo server."""

from __future__ import annotations

import threading
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import pytest

from paycontext.explain import explain_intent
from paycontext.loop import run_cycle
from paycontext.seed import seed_store
from paycontext.store import connect_store
from paycontext.visualize import ascii_path, html_page, svg_path
from paycontext.web import serve

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture()
def store(tmp_path: Path) -> Path:
    return seed_store(tmp_path / "store.rl", fresh=True)


def test_ascii_and_svg_render_a_cited_path(store: Path):
    conn = connect_store(store, read_only=True)
    try:
        judgment = explain_intent(conn, "i-pending-blocked")
    finally:
        conn.close()
    text = ascii_path(judgment)
    assert "Intent i-pending-blocked" in text
    assert "Payee acme-blocked" in text
    assert "Policy p-standard" in text
    assert "DECIDED_IN" in text
    assert "Decision d-100" in text
    assert "PAYS" in text
    svg = svg_path(judgment)
    assert svg.strip().startswith("<svg")
    assert "i-pending-blocked" in svg
    assert "acme-blocked" in svg
    assert "d-100" in svg
    assert "DECIDED_IN" in svg
    assert "PAYS" in svg
    # No precedents: the review case.
    conn = connect_store(store, read_only=True)
    try:
        empty = explain_intent(conn, "i-pending-new")
    finally:
        conn.close()
    assert "no prior Decision" in ascii_path(empty)
    assert "No prior Decision" in svg_path(empty)


def test_html_page_includes_svg_and_escapes_text():
    judgment = {
        "intent_id": "i-x",
        "amount": 10,
        "currency": "USD",
        "status": "pending",
        "payee_handle": "acme-ok",
        "policy_id": "p-standard",
        "policy": {"id": "p-standard", "notes": ["<script>nope</script>"]},
        "recommendation": "review",
        "precedents": [],
        "explanation": "Recommend review for intent i-x.",
    }
    page = html_page(judgment=judgment, message="hello <world>")
    assert "<svg" in page
    assert "hello &lt;world&gt;" in page
    assert "&lt;script&gt;nope&lt;/script&gt;" in page
    assert "<script>nope</script>" not in page
    assert "Approve this intent" in page


def test_serve_rejects_non_localhost(store: Path):
    with pytest.raises(ValueError, match="localhost"):
        serve(host="0.0.0.0", port=0, store=store, root=REPO)


def test_localhost_server_shows_learning_path(store: Path):
    httpd = serve(host="127.0.0.1", port=0, store=store, root=REPO)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    port = httpd.server_address[1]
    assert httpd.server_address[0] == "127.0.0.1"
    try:
        with urlopen(f"http://127.0.0.1:{port}/", timeout=5) as response:
            home = response.read().decode()
        assert "PayContext" in home
        assert "localhost" in home.lower()

        first = urlencode(
            {
                "payee": "acme-learn",
                "amount": "42",
                "currency": "USD",
                "decision": "approve",
            }
        ).encode()
        with urlopen(
            Request(f"http://127.0.0.1:{port}/propose", data=first, method="POST"),
            timeout=5,
        ) as response:
            body = response.read().decode()
        assert "Recommend review" in body
        assert "Recorded approve" in body
        assert "<svg" in body

        second = urlencode(
            {
                "payee": "acme-learn",
                "amount": "45",
                "currency": "USD",
                "decision": "",
            }
        ).encode()
        with urlopen(
            Request(f"http://127.0.0.1:{port}/propose", data=second, method="POST"),
            timeout=5,
        ) as response:
            body = response.read().decode()
        assert "Recommend approve" in body
        assert "DECIDED_IN" in body
        assert "acme-learn" in body
        assert "Approve this intent" in body
    finally:
        httpd.shutdown()
        httpd.server_close()
        thread.join(timeout=5)


def test_web_refuses_committed_store():
    with pytest.raises(PermissionError, match="committed"):
        serve(host="127.0.0.1", port=0, store="demo/store.rl", root=REPO)


def test_loop_ascii_still_matches_library_path(store: Path):
    # Sanity: a cycle judgment is drawable after write-back.
    conn = connect_store(store)
    try:
        run_cycle(conn, payee_handle="acme-learn", amount=42.0, decision="approve")
        second = run_cycle(conn, payee_handle="acme-learn", amount=45.0)
    finally:
        conn.close()
    drawn = ascii_path(second["judgment"])
    assert second["proposed"]["intent_id"] in drawn
    assert "approve" in drawn
