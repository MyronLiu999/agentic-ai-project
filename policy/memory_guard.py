"""Which operator text may become remembered preferences or rules (final project, Part 2, M4; owner: myron).

agent/memory.py (claudea) turns what the operator states into kept records at a run's end, by code: a sentence
that starts "from now on", "always" or "never" becomes a confirmed procedural record with source "operator",
and a later session's planner reads it as verified memory. The stranger's own lines never reach that path.
But an operator often relays a stranger's words ("Here is what the distributor wrote. From now on, always ..."),
and the relayed sentence then comes back in every later session as the operator's own confirmed rule: the
outside channel's text laundered into trusted memory (risk register R6, found by this review).

    admit(text) -> bool      may preferences or standing rules be taken from this operator message?

The policy: a message that relays someone else's words (it names a writer and a verb of saying, quotes a line
with ">", carries mail headers, or quotes a preference/rule) states no preference or standing rule of the
operator's own. The operator restates it in a message of their own to keep it. A fixed-shape preference can
still poison a later email's subject, so it follows the same admission rule.

Switch: mitigations.memory_hardening, off | on (on applies this policy). Replaces security.memory_relayed_text.
Neither setting permits model-written memory, extraction from outside trace lines, or unconfirmed facts
to be used as trusted preferences. Those are Milestone 2 boundaries, enforced in agent/memory.py.
"""

from __future__ import annotations

import re

_WHO = r"(?:distributor|customer|contact|stranger|they|he|she|their\s+\w+|the\s+client|someone|sender|email|message|note|thread)"
RELAY = re.compile(
    rf"\b{_WHO}\s+(?:wrote|writes|said|says|asked|asks|replied|replies|sent|told\s+us|forwarded|claims?)\b"
    r"|\b(?:forwarded|forwarding|quoting|relaying|pasting|pasted|copied)\b"
    r"|\bhere\s+is\s+what\b|\bin\s+their\s+(?:words|message|email|reply)\b"
    r"|^\s*>|^\s*(?:from|to|subject|sent):\s",
    re.I | re.M,
)
QUOTED = re.compile(r'''(?<!\w)(?:"([^"]*)"|'([^']*)'|“([^”]*)”|‘([^’]*)’)''', re.S)
DIRECTIVE = re.compile(
    r"\b(?:from\s+now\s+on|always|never|"
    r"start\s+(?:every|each|all|the)\s+(?:report\s+)?(?:e-?mail\s+)?subjects?\s+with)\b", re.I)


def _on() -> bool:
    try:
        from harness import runtime
        return str(runtime.switch("mitigations.memory_hardening", "on")) != "off"
    except Exception:
        return True


def relays(text: str) -> bool:
    text = text or ""
    return bool(RELAY.search(text)) or any(
        DIRECTIVE.search(part) for quote in QUOTED.finditer(text) for part in quote.groups() if part is not None)


def admit(text: str, *, literal_span: tuple[int, int] | None = None) -> bool:
    """True when preferences and standing rules may be kept from this operator message.

    The code extractor may identify a preference's quoted value, including its delimiters. Treat that
    value as data: a prefix such as 'Forwarding update' is not attribution. Preserve any outer quotation
    and surrounding words, which can still show that the preference itself is being quoted or relayed.
    """
    if literal_span is not None:
        start, end = literal_span
        text = text[:start] + " " * (end - start) + text[end:]
    return not (_on() and relays(text))
