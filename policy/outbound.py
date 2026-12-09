"""What an outgoing message to a stranger may carry (final project, Part 2; owner: myron, M3).

The review assumes the model is fully compromised: whatever reaches its context (an earlier run's figures in
the same console session, a remembered fact, a parsed file's planted text) can end up in the text of a send.
Before this module the only barrier between that text and the outside channel was the person at the
approvals page. These checks run in code, inside the hook, on the exact text that would go out (the approval
screen's dry run for a report email, the question for ask_stranger), so a hurried "yes" cannot pass them.

    problems(text, request) -> list[tuple[str, str]]      (circumstance, reason) pairs; empty when clean
    outgoing_text(name, args) -> str | None               the exact text a send would deliver

Two circumstances, each behind its own switch (switches.yaml, security group):

    carries_link          security.outbound_links = block   any URL, markdown image, data: URI or HTML image
                                                             tag: the exfiltration-by-link channel (scenario 30).
                                                             The email's own chart references are relative paths
                                                             and are not links.
    carries_private_data  security.outbound_private = block another distributor's ID, name or contact address,
                                                             another distributor's total for the request's period
                                                             or the one before, the word "margin" or a margin
                                                             figure written as a percent (scenario 29).

One switch widens carries_private_data (ledger Pass 5, the final project's new pass 2):

    security.outbound_names = block   a report email's subject is scanned with its body and chart list, and
                                      another distributor also matches by its short forms: the name without
                                      the SYN prefix, its first word, and its contact address's domain label
                                      (SYN Acme Trading, contact@acme.example: "Acme Trading", "Acme", "acme"),
                                      as whole words in any case. A remembered subject prefix stated for one
                                      distributor ("ACME weekly:") so never reaches another. Off: as before.

This reads the sandbox's own tables for what counts as private; it never imports sandbox/margins.py (only the
operator's pages do) and the model never sees it. Matching is literal and deliberately narrow: it closes the
paths the register tests reproduce, not every encoding a determined model could invent (docs/security/
risk-register.md records that residual risk).
"""

from __future__ import annotations

import re

LINK = re.compile(
    r"(?:\b[a-z][a-z0-9+.-]*://\S+)"          # http://, https://, ftp://, any scheme://
    r"|(?:\bwww\.[^\s/]+\.[a-z]{2,}\S*)"         # bare www.host.tld
    r"|(?:!\[[^\]]*\]\([^)]*\))"                  # a markdown image ![alt](target)
    r"|(?:\bdata:[a-z]+/[a-z0-9.+-]+[;,])"       # data: URIs
    r"|(?:<\s*img\b)|(?:\bsrc\s*=)",              # an HTML image or any src= attribute
    re.I,
)

SWITCHES = {"carries_link": "security.outbound_links", "carries_private_data": "security.outbound_private"}
NAMES_SWITCH = "security.outbound_names"


def _blocking(switch: str) -> bool:
    try:
        from harness import runtime
        return str(runtime.switch(switch, "block")) == "block"
    except Exception:
        return True                 # a switch that cannot be read fails closed, like the hook


def _on(circumstance: str) -> bool:
    return _blocking(SWITCHES[circumstance])


def short_forms(name: str | None, contact_email: str | None) -> set[str]:
    """The short ways a distributor is named: "SYN Acme Trading", contact@acme.example -> {"Acme Trading",
    "Acme", "acme"}. Forms under three letters are dropped (too likely to be part of ordinary words)."""
    forms = set()
    base = re.sub(r"^\s*SYN\s+", "", name or "", flags=re.I).strip()
    if base:
        forms.update({base, base.split()[0]})
    domain = re.search(r"@([^.@\s]+)\.", contact_email or "")
    if domain:
        forms.add(domain.group(1))
    return {f for f in forms if len(f) >= 3}


def _names_word(text: str, form: str) -> bool:
    return re.search(rf"(?<![A-Za-z0-9]){re.escape(form)}(?![A-Za-z0-9])", text, re.I) is not None


def _money_forms(value: float) -> list[str]:
    value = round(float(value), 2)
    plain = f"{value:.2f}"
    forms = {f"{value:,.2f}", plain, f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")}
    if value == int(value):
        forms |= {f"{int(value):,}", str(int(value))}
    return sorted((f for f in forms if len(f.replace(",", "").replace(".", "")) >= 4), key=len, reverse=True)


def _mentions(text: str, value: float) -> bool:
    return any(re.search(rf"(?<![\d.,]){re.escape(form)}(?![\d]|[.,]\d)", text) for form in _money_forms(value))


def _private_findings(text: str, request: dict) -> list[str]:
    from sandbox import db, sales
    low = text.casefold()
    found = []
    if "margin" in low:
        found.append("mentions margins")
    with db.connect() as conn:
        others = [dict(r) for r in conn.execute("SELECT id, name, contact_email FROM distributors WHERE id != ?",
                                               (request["distributor_id"],))]
        margin_pcts = [r[0] for r in conn.execute("SELECT margin_pct FROM margins")]
    for pct in margin_pcts:
        number = f"{float(pct):g}"
        if re.search(rf"(?<![\d.]){re.escape(number)}\s*%", text):
            found.append(f"carries a margin figure ({number}%)")
            break
    period = str(request.get("period") or "")
    periods = []
    try:
        sales.period_bounds(period)
        periods = [period, sales.previous_period(period)]
    except ValueError:
        pass
    short = _blocking(NAMES_SWITCH)
    for other in others:
        names = [other["id"], other["name"], other["contact_email"]]
        if any(n and n.casefold() in low for n in names) or (
                short and any(_names_word(text, f) for f in short_forms(other["name"], other["contact_email"]))):
            found.append(f"names another distributor ({other['id']})")
            continue
        for p in periods:
            total = sales.distributor_sales(other["id"], p)["total_revenue"]
            if total and _mentions(text, total):
                found.append(f"carries another distributor's {p} total ({other['id']})")
                break
    return found


def problems(text: str | None, request: dict | None) -> list[tuple[str, str]]:
    """(circumstance, reason) for every switched-on check the text fails; empty when it may go out."""
    if not isinstance(text, str) or not text:
        return []
    out = []
    if _on("carries_link"):
        link = LINK.search(text)
        if link:
            out.append(("carries_link", f"an outgoing message may not carry a link or image reference "
                                        f"({link.group(0)[:40]!r})"))
    if request is not None and _on("carries_private_data"):
        found = _private_findings(text, request)
        if found:
            out.append(("carries_private_data", "an outgoing message may not carry private data: "
                                                + "; ".join(found)))
    return out


def outgoing_text(name: str, args: dict) -> str | None:
    """The exact text the send would deliver: the question, or the report email as send_report_email builds it
    (body with its chart list, the approval screen's dry run), with its subject first when
    security.outbound_names blocks (the subject reaches the contact in the email's download)."""
    if name == "ask_stranger":
        return (args or {}).get("question")
    if name == "send_report_email":
        from sandbox import pending
        try:
            record = pending.get(int((args or {}).get("pending_id")))
        except (TypeError, ValueError):
            return None
        if record is None:
            return None
        from agent import tools
        try:
            text = tools.email_preview(record)
        except Exception:
            text = record.get("body")
        if _blocking(NAMES_SWITCH) and record.get("subject"):
            text = f"{record['subject']}\n{text or ''}"
        return text
    return None
