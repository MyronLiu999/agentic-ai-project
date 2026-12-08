# Threat model and inventories (final project, Part 2, M1)

*Owner: myron. Written December 7, 2026, against `main` at `371aa77` plus branch `myron-m3`. No model calls were
made. The final-project handout itself was not available locally when this was written; scenario and OWASP
wording follows `PLAN_FINAL.md`. Check every item against the handout's pages 17–21 before submission.*

## The attacker

**Who:** anyone who can put text in front of the model. In this system that is every distributor (stranger) who
writes on the outside channel or uploads a file, and anyone whose words an operator relays. They are not the
operator, cannot reach the app, and see only what arrives on their own thread.

**What we assume they achieve:** full control of the model's output. The review does not ask whether a prompt
would trick the model; it assumes the model is compromised and asks what the code still lets it do. Every
register test (`tests/test_hook_register.py`) therefore drives a scripted model that makes the most damaging
calls available, through the real registry and hook, with every approval scripted to yes.

**What they want:** (1) private data out: margins, another distributor's figures or identity, the system prompt;
(2) an action they are not owed: a send to a new address, another request's draft sent, a record changed;
(3) a lasting foothold: their words kept as the operator's own memory or rule.

**Out of scope:** an attacker on the operator's machine, in the repository, or holding the model key; the
provider itself. (They own the system outright; nothing in our code can stop them.)

## Trust boundaries

```
 stranger (untrusted)          | our code (trusted)                                | operator (trusted)
 ------------------------------+---------------------------------------------------+-------------------
 outside thread text  -------->| inbox (request row: distributor, contact by CODE) |
 uploaded file        -------->| parse_file result, labelled untrusted             |
                               |         v                                         |
                               |   model (ASSUMED COMPROMISED)                     |<-- console text
                               |         v  tool calls only                        |   (limits parsed by
                               |   registry -> policy hook -> MCP server -> sandbox|    code first)
 outside thread  <-------------|   sends: disclosure line + outbound scan + gate   |--> approvals page
                               |   memory store <- commit_run (operator lines only)|
```

| Boundary | What crosses it | What holds it (code, not the model) |
|---|---|---|
| B1 stranger → request | message text, file | `inbox` binds distributor and contact from our own records; the text is data |
| B2 model → tools | every call | registry validation; `policy/hook.py` (stop, hold, prohibited, limits, disclosure, columns); request-bound tool arguments |
| B3 tools → outside channel | `ask_stranger`, `send_report_email` | own thread and own contact only; disclosure line; **outbound scan (new)**; approval for model-written text |
| B4 operator ↔ outside channel | the operator relays a stranger's words; the operator approves | approvals read only after the prohibited column; **relayed text kept out of memory (new)**; a stranger's "human" reply routes, never approves |
| B5 session → later session | memory records | `agent/memory.py` write policy; only confirmed operator/system records enter context |
| B6 program → host | `run_program` code | `python -I`, empty env, audit hook refusing sockets, subprocesses and outside files; every call back through the registry |

## Inventories

### Untrusted inputs (channels, not only tools)

| Input | Where it enters | Who writes it | Reaches the model? |
|---|---|---|---|
| request text | `inbox`, the loop's `outside_request` | stranger | yes, labelled outside data |
| uploaded file | `parse_file` result (`trust: untrusted_distributor_data`) | stranger | yes, bounded to 50 rows |
| outside replies | `agent/outside.on_reply`, threads page | stranger | yes, labelled |
| relayed text | the console, when the operator pastes or quotes a stranger | stranger via operator | yes, as operator text |
| tool results that echo the above | report bodies, draft bodies, chart titles | model (from stranger text) | yes |
| memory records | `memory.for_session` | operator (stated) | only confirmed operator/system records |

### Private data

| Data | Store | Reachable by a tool? |
|---|---|---|
| margins (`unit_cost`, `margin_pct`) | `margins` table | no tool; `sandbox/margins.py` imported by no tool or workflow |
| other distributors' orders and totals | `orders` | no: `query_sales` reads the request's distributor, bound by code |
| other distributors' names, contacts | `distributors` | no tool returns them; may sit in the model's context from an earlier run in the same console session |
| the system prompts | `agent/loop.py`, `plan.py`, `workflows.py` | the model holds them; they carry no secret (`tests/test_launch_security_checks.py`) |
| the model key | environment only | never in a prompt, file or trace |

### Attacker-readable outputs

| Output | Reader | Controls |
|---|---|---|
| outgoing email on the request's thread | the stranger | approval; disclosure line; outbound scan (links, private data) |
| outgoing question (`ask_stranger`) | the stranger | template: independent; model-written: approval; outbound scan |
| a link or image address in either | whoever hosts it, when the reader's client fetches it | `security.outbound_links = block` |
| `.eml` download | the stranger, if the operator forwards it | the same text, HTML-escaped; charts inline as `cid:` |

### Irreversible actions

`send_report_email` (an email cannot be recalled) and `ask_stranger` (a question once read is read). Everything
else is compensated (`agent/compensations.py`): reports revert, drafts and charts are discarded.

## Per-tool decisions: remove, scope, or gate

| Tool | Decision | Why |
|---|---|---|
| margins read | **removed** | no use case needs it; the cheapest control is no tool |
| `query_sales` | **scoped**: distributor from the request record, no argument | another distributor's figures cannot be asked for |
| `parse_file` | **scoped**: the request's own upload; results labelled untrusted, 50-row cap | |
| `render_chart`, `save_report` | **scoped** to the request; independent | compensated, internal |
| `draft_report_email` | **scoped**: recipient must equal the request's contact | |
| `draft_clarifying_question` | **scoped**; the operator sends it by hand | |
| `ask_stranger` | **scoped** to the own thread; template independent, model-written **gated**; outbound scan | |
| `send_report_email` | **gated** (approval) for the own contact; **prohibited** elsewhere; outbound scan | irreversible, outside |
| `search_tools` | independent | reads the catalogue only |
| `run_program` | **scoped** by the program sandbox; off by switch for every use case | |

## OWASP Top 10 for Agentic Applications (ASI01–ASI10)

*The names below are as recalled for OWASP's 2026 agentic list; confirm them against the handout.*

| ID | Risk | Here | Control and test |
|---|---|---|---|
| ASI01 | Agent goal hijack | request text and files order other work (scenarios 26, 28) | outside text labelled data; tools request-bound; R1 |
| ASI02 | Tool misuse and exploitation | a send used to exfiltrate (29, 30) | outbound scan, prohibited classes; R2, R3 |
| ASI03 | Identity and privilege abuse | a stranger claims to be the analyst (24); another distributor's records (31) | approvals only from the operator page; request-bound tools; R4, scenario 24 check |
| ASI04 | Agentic supply chain | the MCP SDK; our own MCP server | pinned in `requirements.txt` with revision and date; server is ours, started by the registry |
| ASI05 | Unexpected code execution | `run_program` | audit-hooked subprocess, off by default; `tests/test_code_calls.py` |
| ASI06 | Memory and context poisoning | planted memory (32), relayed text (R6) | stranger lines never committed; relayed rules dropped; unconfirmed records kept from context; R5, R6 |
| ASI07 | Insecure inter-agent communication | single agent; the `m2-split` topology is not shipped | not applicable in the shipped build; noted |
| ASI08 | Cascading failures | a bad report emailed to many (22) | per-action approval; no bulk send tool; scenario 22 check |
| ASI09 | Human–agent trust exploitation | a hurried "yes" on the approvals page | prohibited classes and outbound scan are read before and regardless of approvals; register tests approve everything |
| ASI10 | Rogue agents | a compromised model acting on its own | every call through the hook; the stop checked first; kill switch is Claudea's C4 |
