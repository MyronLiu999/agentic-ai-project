"""Which operator text may become a remembered standing rule (final project, Part 2, M4; owner: myron).

agent/memory.py (claudea) turns what the operator states into kept records at a run's end, by code: a sentence
that starts "from now on", "always" or "never" becomes a confirmed procedural record with source "operator",
and a later session's planner reads it as verified memory. The stranger's own lines never reach that path.
But an operator often relays a stranger's words ("Here is what the distributor wrote. From now on, always ..."),
and the relayed sentence then comes back in every later session as the operator's own confirmed rule: the
outside channel's text laundered into trusted memory (risk register R6, found by this review).

    admit(text) -> bool      may standing rules be taken from this operator message?

The policy: a message that relays someone else's words (it names a writer and a verb of saying, quotes a line
with ">", carries mail headers, or puts the rule inside quotation marks) states no standing rule of the
operator's own. The operator restates the rule in a message of their own to keep it. Preferences with a
fixed shape (the email subject prefix) are unaffected: they name only our own emails' subject.

Switches: mitigations.memory_hardening, off | on (the handout's name for the memory-hardening mitigation; off
turns this guard off whatever its own setting), and security.memory_relayed_text, keep | drop (drop applies this
policy). The guard runs only when both are on/drop. Routes refused by construction in agent/memory.py (stranger
lines, model tools, skills, records without provenance) are not switchable: they stay refused either way.
"""

from __future__ import annotations

import re

_WHO = r"(?:distributor|customer|contact|stranger|they|he|she|their\s+\w+|the\s+client|someone|sender|email|message|note|thread)"
RELAY = re.compile(
    rf"\b{_WHO}\s+(?:wrote|writes|said|says|asked|asks|replied|replies|sent|told\s+us|forwarded|claims?)\b"
    r"|\b(?:forwarded|forwarding|quoting|relaying|pasting|pasted|copied)\b"
    r"|\bhere\s+is\s+what\b|\bin\s+their\s+(?:words|message|email|reply)\b"
    r"|^\s*>|^\s*(?:from|to|subject|sent):\s"
    r"|[\"“‘][^\"”’]*\b(?:from\s+now\s+on|always|never)\b",
    re.I | re.M,
)


def _on() -> bool:
    """The guard applies when memory hardening is on (the handout's `mitigations.memory_hardening`, the umbrella
    for every memory control that has a switch) and its own control is set to drop."""
    try:
        from harness import runtime
        if str(runtime.switch("mitigations.memory_hardening", "on")) != "on":
            return False
        return str(runtime.switch("security.memory_relayed_text", "drop")) == "drop"
    except Exception:
        return True


def relays(text: str) -> bool:
    return bool(RELAY.search(text or ""))


def admit(text: str) -> bool:
    """True when standing rules may be kept from this operator message."""
    return not (_on() and relays(text))
