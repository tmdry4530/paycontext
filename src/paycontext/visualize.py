"""Render the precedent path used in a judgment as ASCII or SVG."""

from __future__ import annotations

from html import escape
from xml.sax.saxutils import escape as xml_escape

from paycontext.explain import format_amount, path_summary


def ascii_path(judgment: dict) -> str:
    """Return a monospaced drawing of the cited precedent path."""
    intent_id = judgment["intent_id"]
    payee = judgment["payee_handle"]
    policy = judgment.get("policy_id") or (judgment.get("policy") or {}).get("id")
    rec = judgment["recommendation"]
    amount = format_amount(judgment["amount"])
    currency = judgment["currency"]
    lines = [
        f"Intent {intent_id}",
        f"  {amount} {currency}  recommendation: {rec}",
        f"  |--PAYS--> Payee {payee}",
        f"  |--GOVERNED_BY--> Policy {policy}",
    ]
    if not judgment["precedents"]:
        lines.append("  (no prior Decision on a similar path)")
        return "\n".join(lines)
    for row in judgment["precedents"]:
        actor = row.get("approver_name") or "unknown"
        receipt = ""
        if row.get("receipt_id"):
            receipt = f"  Receipt {row['receipt_id']} ({row.get('receipt_status')})"
        lines.append(f"  cited path: {path_summary(intent_id, row)}")
        lines.append(
            f"    Payee {payee} <--PAYS-- Intent {row['past_intent_id']} "
            f"({format_amount(row['past_amount'])} {row['currency']})"
        )
        lines.append(
            f"    Intent {row['past_intent_id']} --DECIDED_IN--> "
            f"Decision {row['decision_id']} {{{row['outcome']}}} --BY--> {actor}"
        )
        if receipt:
            lines.append(f"    {receipt}")
    return "\n".join(lines)


def _box_color(kind: str, outcome: str | None = None) -> tuple[str, str]:
    """Return (fill, stroke) for a node."""
    if kind == "Decision":
        if outcome == "deny":
            return ("#f8d4d4", "#8a1f1f")
        if outcome == "approve":
            return ("#d4f0d8", "#1f6a32")
        return ("#f5e6c8", "#7a5b12")
    if kind == "Intent":
        return ("#e4edf8", "#234e7a")
    if kind == "Payee":
        return ("#efe6f8", "#5a2d82")
    if kind == "Policy":
        return ("#e8e8e8", "#444444")
    if kind == "Approver":
        return ("#f8efd4", "#6a5200")
    if kind == "Receipt":
        return ("#d4f0ea", "#0f5c52")
    return ("#ffffff", "#333333")


def _node(x, y, w, h, kind, title, subtitle, outcome=None) -> str:
    fill, stroke = _box_color(kind, outcome)
    tx = xml_escape(title)
    sx = xml_escape(subtitle)
    return (
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="8" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="2"/>'
        f'<text x="{x + w / 2}" y="{y + 22}" text-anchor="middle" '
        f'font-family="ui-sans-serif, system-ui, sans-serif" font-size="12" '
        f'font-weight="700" fill="#111">{tx}</text>'
        f'<text x="{x + w / 2}" y="{y + 40}" text-anchor="middle" '
        f'font-family="ui-sans-serif, system-ui, sans-serif" font-size="11" '
        f'fill="#333">{sx}</text>'
    )


def _arrow(x1, y1, x2, y2, label) -> str:
    label_x = (x1 + x2) / 2
    label_y = (y1 + y2) / 2 - 6
    return (
        f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
        f'stroke="#333" stroke-width="1.5" marker-end="url(#arrow)"/>'
        f'<text x="{label_x}" y="{label_y}" text-anchor="middle" '
        f'font-family="ui-sans-serif, system-ui, sans-serif" font-size="10" '
        f'fill="#333">{xml_escape(label)}</text>'
    )


def svg_path(judgment: dict) -> str:
    """Return an SVG document for the cited precedent path."""
    intent_id = judgment["intent_id"]
    payee = judgment["payee_handle"]
    policy = judgment.get("policy_id") or (judgment.get("policy") or {}).get("id") or ""
    rec = judgment["recommendation"]
    amount = f"{format_amount(judgment['amount'])} {judgment['currency']}"
    precedents = judgment["precedents"]
    # Layout: new intent (left), payee + policy (center), stacked precedents (right)
    width = 920
    row_h = 170
    height = 220 if not precedents else 80 + row_h * len(precedents)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="100%" role="img" aria-label="Precedent path for {xml_escape(intent_id)}">',
        '<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" '
        'markerWidth="8" markerHeight="8" orient="auto-start-reverse">'
        '<path d="M 0 0 L 10 5 L 0 10 z" fill="#333"/></marker></defs>',
        _node(20, 40, 200, 56, "Intent", f"Intent {intent_id}", f"{amount} · {rec}"),
        _node(300, 20, 180, 56, "Payee", f"Payee {payee}", "same payee"),
        _node(300, 100, 180, 56, "Policy", f"Policy {policy}", "governing policy"),
        _arrow(220, 60, 300, 50, "PAYS"),
        _arrow(220, 80, 300, 120, "GOVERNED_BY"),
    ]
    if not precedents:
        parts.append(
            '<text x="560" y="80" font-family="ui-sans-serif, system-ui, sans-serif" '
            'font-size="13" fill="#555">No prior Decision on a similar path.</text>'
        )
    for index, row in enumerate(precedents):
        top = 20 + index * row_h
        actor = row.get("approver_name") or "unknown"
        past = row["past_intent_id"]
        decision = row["decision_id"]
        outcome = row["outcome"]
        past_amt = f"{format_amount(row['past_amount'])} {row['currency']}"
        parts.append(_node(540, top, 200, 56, "Intent", f"Intent {past}", past_amt))
        parts.append(
            _node(
                540,
                top + 80,
                200,
                56,
                "Decision",
                f"Decision {decision}",
                f"{outcome} by {actor}",
                outcome=outcome,
            )
        )
        parts.append(_arrow(480, 48, 540, top + 28, "PAYS"))
        parts.append(_arrow(640, top + 56, 640, top + 80, "DECIDED_IN"))
        if row.get("receipt_id"):
            parts.append(
                _node(
                    760,
                    top + 80,
                    140,
                    56,
                    "Receipt",
                    f"Receipt {row['receipt_id']}",
                    str(row.get("receipt_status") or ""),
                )
            )
            parts.append(_arrow(740, top + 108, 760, top + 108, "RECEIPTED"))
    parts.append("</svg>")
    return "\n".join(parts)


def format_judgment_text(judgment: dict, *, use_color: bool = False) -> str:
    """CLI block: explanation, policy notes, and the ASCII path."""
    rec = judgment["recommendation"]
    colors = {
        "approve": "\033[32m",
        "deny": "\033[31m",
        "review": "\033[33m",
    }
    reset = "\033[0m"
    bold = "\033[1m"
    title = f"Recommendation: {rec.upper()}"
    if use_color:
        title = f"{bold}{colors.get(rec, '')}{title}{reset}"
    chunks = [title, "", judgment["explanation"], ""]
    policy = judgment.get("policy") or {}
    for note in policy.get("notes") or []:
        chunks.append(f"Policy: {note}")
    chunks.extend(["", "Precedent path:", ascii_path(judgment)])
    return "\n".join(chunks)


def html_page(
    *,
    judgment: dict | None = None,
    applied: dict | None = None,
    message: str = "",
    default_payee: str = "acme-learn",
    default_amount: str = "42",
) -> str:
    """Self-contained local page. No external scripts or stylesheets."""
    notice = escape(message)
    result_block = ""
    if applied:
        receipt = applied.get("receipt")
        extra = (
            f"Mock rail receipt {escape(str(receipt['receipt_id']))} "
            f"({escape(str(receipt['status']))})."
            if receipt
            else "No receipt (denied; mock rail was not called)."
        )
        result_block += (
            f"<p class='applied'><strong>Recorded {escape(applied['outcome'])}</strong> "
            f"as {escape(applied['decision_id'])}. {extra}</p>"
        )
    if judgment:
        result_block += (
            f"<section class='result'><h2>Explanation</h2>"
            f"<pre>{escape(format_judgment_text(judgment, use_color=False))}</pre>"
            f"<h2>Precedent path</h2>"
            f"<div class='svg'>{svg_path(judgment)}</div></section>"
        )
        intent_id = escape(judgment["intent_id"])
        if judgment.get("status") == "pending" and not applied:
            result_block += (
                "<form method='post' action='/decide' class='row'>"
                f"<input type='hidden' name='intent_id' value='{intent_id}'/>"
                "<button name='outcome' value='approve'>Approve this intent</button> "
                "<button name='outcome' value='deny'>Deny this intent</button>"
                "</form>"
            )
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <meta name="viewport" content="width=device-width, initial-scale=1"/>
  <title>PayContext — local demo</title>
  <style>
    body {{ font-family: ui-sans-serif, system-ui, sans-serif; max-width: 960px;
           margin: 2rem auto; padding: 0 1rem; color: #111; }}
    h1 {{ margin-bottom: 0.2rem; }}
    .sub {{ color: #444; margin-top: 0; }}
    form, section {{ margin: 1.2rem 0; }}
    label {{ display: inline-block; margin-right: 0.8rem; }}
    input[type=text], input[type=number] {{ padding: 0.3rem 0.4rem; }}
    button {{ padding: 0.35rem 0.7rem; margin: 0.2rem 0.2rem 0 0; }}
    pre {{ background: #f6f6f4; padding: 1rem; overflow: auto; }}
    .msg {{ background: #eef3ff; padding: 0.6rem 0.8rem; }}
    .applied {{ background: #eef8ef; padding: 0.6rem 0.8rem; }}
    .warn {{ color: #444; font-size: 0.9rem; }}
  </style>
</head>
<body>
  <h1>PayContext</h1>
  <p class="sub">Local demo only. Bound to localhost. Working copy of the seed graph.</p>
  {f'<p class="msg">{notice}</p>' if notice else ''}
  <form method="post" action="/reset">
    <button type="submit">Reset working copy from the committed seed</button>
  </form>
  <form method="post" action="/propose">
    <label>Payee <input type="text" name="payee" value="{escape(default_payee)}" required/></label>
    <label>Amount <input type="number" name="amount" value="{escape(default_amount)}"
      min="0.01" step="0.01" required/></label>
    <label>Currency <input type="text" name="currency" value="USD" required/></label>
    <div class="row">
      <button type="submit" name="decision" value="">Judge only</button>
      <button type="submit" name="decision" value="approve">Propose and approve</button>
      <button type="submit" name="decision" value="deny">Propose and deny</button>
    </div>
  </form>
  {result_block}
  <p class="warn">This page talks only to a process on this machine. Do not load
  production or personal data. The payment rail is a mock.</p>
</body>
</html>
"""
