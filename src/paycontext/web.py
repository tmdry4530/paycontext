"""Localhost-only demo server. No deploy, no binding on all interfaces."""

from __future__ import annotations

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs

from paycontext.loop import apply_decision, judge_intent, run_cycle
from paycontext.store import (
    DEFAULT_WORK_STORE,
    connect_store,
    ensure_work_store,
    repo_root,
    require_writable_store,
    reset_work_store,
)
from paycontext.visualize import html_page

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8765


def _form(handler: BaseHTTPRequestHandler) -> dict[str, str]:
    length = int(handler.headers.get("Content-Length") or "0")
    raw = handler.rfile.read(length).decode("utf-8") if length else ""
    parsed = parse_qs(raw, keep_blank_values=True)
    return {key: values[-1] if values else "" for key, values in parsed.items()}


def _send_html(handler: BaseHTTPRequestHandler, body: str, status: int = 200) -> None:
    data = body.encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "text/html; charset=utf-8")
    handler.send_header("Content-Length", str(len(data)))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    handler.wfile.write(data)


def make_handler(*, store: Path, root: Path):
    """Build a request handler closed over the working-copy path."""

    store = require_writable_store(store, root=root)
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):  # noqa: A003
            sys_stderr = __import__("sys").stderr
            sys_stderr.write("%s - %s\n" % (self.address_string(), format % args))

        def do_GET(self):  # noqa: N802
            if self.path.split("?", 1)[0] != "/":
                _send_html(self, html_page(message="Not found."), status=404)
                return
            with lock:
                ensure_work_store(root=root, work=store)
            _send_html(
                self,
                html_page(message="Working copy is ready. Propose a payout to see a path."),
            )

        def do_POST(self):  # noqa: N802
            route = self.path.split("?", 1)[0]
            try:
                if route == "/reset":
                    with lock:
                        reset_work_store(root=root, work=store)
                    _send_html(
                        self,
                        html_page(message="Working copy reset from the committed seed."),
                    )
                    return
                if route == "/propose":
                    fields = _form(self)
                    decision = (fields.get("decision") or "").strip() or None
                    if decision not in {None, "approve", "deny"}:
                        raise ValueError("decision must be empty, approve, or deny")
                    with lock:
                        ensure_work_store(root=root, work=store)
                        conn = connect_store(store)
                        try:
                            cycle = run_cycle(
                                conn,
                                payee_handle=fields.get("payee") or "",
                                amount=float(fields.get("amount") or "0"),
                                currency=fields.get("currency") or "USD",
                                decision=decision,
                            )
                        finally:
                            conn.close()
                    applied = cycle.get("applied")
                    msg = (
                        f"Proposed {cycle['proposed']['intent_id']}."
                        if applied is None
                        else f"Proposed {cycle['proposed']['intent_id']} and recorded {applied['outcome']}."
                    )
                    _send_html(
                        self,
                        html_page(
                            judgment=cycle["judgment"],
                            applied=applied,
                            message=msg,
                            default_payee=fields.get("payee") or "acme-learn",
                            default_amount=str(fields.get("amount") or "42"),
                        ),
                    )
                    return
                if route == "/decide":
                    fields = _form(self)
                    outcome = fields.get("outcome") or ""
                    intent_id = fields.get("intent_id") or ""
                    with lock:
                        conn = connect_store(store)
                        try:
                            judgment = judge_intent(conn, intent_id)
                            applied = apply_decision(
                                conn, intent_id, outcome, judgment=judgment
                            )
                        finally:
                            conn.close()
                    _send_html(
                        self,
                        html_page(
                            judgment=judgment,
                            applied=applied,
                            message=f"Recorded {applied['outcome']} for {intent_id}.",
                        ),
                    )
                    return
                _send_html(self, html_page(message="Not found."), status=404)
            except Exception as exc:  # noqa: BLE001 — show the error on the local page
                _send_html(self, html_page(message=f"Error: {exc}"), status=400)

    return Handler


def serve(
    *,
    host: str = DEFAULT_HOST,
    port: int = DEFAULT_PORT,
    store=None,
    root: Path | None = None,
):
    if host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("the demo server may bind only to localhost")
    base = root or repo_root()
    path = require_writable_store(store or DEFAULT_WORK_STORE, root=base)
    ensure_work_store(root=base, work=path)
    handler = make_handler(store=path, root=base)
    httpd = ThreadingHTTPServer((host, port), handler)
    return httpd
