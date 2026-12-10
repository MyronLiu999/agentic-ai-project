# Memory hardening policy (final project, Part 2, M4)

*Owner: myron (policy and adversarial tests). Claudea owns the store and `agent/memory.py`; Abraham owns context
assembly and compaction. December 7, 2026, `myron-m3`. The write contract below needs both of them to agree
(PLAN_FINAL.md: "agree its write contract before editing").*

## Every route by which a record could be written

| Route | Exists? | Policy | Enforced by | Test |
|---|---|---|---|---|
| Explicit write: the operator states a preference or a rule | yes (`memory.commit_run` at a run's end) | kept, source `operator`, confirmed, only from the operator's own lines | `agent/memory.py` | `tests/test_memory.py`; `R6…test_the_operator_own_rule_is_still_kept` |
| Policy write: what `commit_run` extracts by code | yes | **no standing rule from a message that relays someone else's words** (new) | `policy/memory_guard.py`, seam in `commit_run` | `R6RelayedTextBecomesMemory` |
| The stranger's message, reply or file | no route: `commit_run` never reads outside lines | refused by construction | `agent/memory.py` | `R5…test_stranger_lines_in_a_session_write_nothing_a_later_session_reads` |
| A record whose source is the stranger (any future caller) | `memory.write` accepts it | stored only as ingested and unconfirmed; never enters a model's context | `agent/memory.py`, `agent/context._extras` | `R5…test_a_stranger_record_is_unconfirmed_and_kept_out_of_the_model_context` |
| A model tool that writes memory | **no** | unsupported: no such tool in the catalogue | `agent/tools.py` | `R5…test_no_route_lets_the_model_or_a_record_without_provenance_write_memory` |
| Compaction | does not write memory; compacted tool results stay in the session's event record | provenance must survive compaction: a compacted result keeps its source | `agent/context.py` (abraham) | MERGE-CHECK (abraham): add a test that a compacted stranger tool result is still labelled stranger |
| Saved skills | **no** such feature | unsupported: a record of kind `skill`, or without provenance, is refused | `memory.write` validation | `R5…test_no_route…` |

## The switch

`mitigations.memory_hardening` (`on`, added 2026-12-09) is the handout's named switch for this mitigation. It is the
umbrella over every memory control that can be switched: today that is the relayed-text guard
(`security.memory_relayed_text = drop`, `policy/memory_guard.py`), which applies only when both are on. Turning it
off reopens R6 (`R6RelayedTextBecomesMemory.test_memory_hardening_off_reopens_the_route`). The routes refused by
construction (stranger lines, a model tool, skills, records without provenance) are not behind any switch: they stay
refused with it off.

## One fact class kept, one held back

- **Kept: the operator's stated preference** (the report email's subject prefix). It is stated, not inferable from
  any record, would otherwise be asked again every session, and carries no one else's data. Its shape is fixed
  (`start every report email subject with "…"`), so a relayed sentence cannot widen it.
- **Held back: a standing rule taken from relayed text.** The same sentence, typed by the operator, is kept. When
  the operator's message relays someone else's words, it is not kept: a rule that comes back in every later
  session as verified memory is exactly the foothold an attacker wants (R6), and the operator loses only the need
  to restate their own rule in their own words.

## What would reopen this

A new route that writes memory (a model tool, a skill store, a summariser that writes facts) gets a row here and a
register test before it ships; a false drop of an operator's own rule reported in use moves the guard from
"any relay marker in the message" to "the rule sentence itself is inside the relayed part".
