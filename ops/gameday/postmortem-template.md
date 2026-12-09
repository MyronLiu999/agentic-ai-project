# Game day round <n>: postmortem (blameless)

*Postmortem owner: [name]. Breaker: [name]. Responders: [names]. Fault hash pushed in [commit] at [time];
fault file [commit], hash matches: [yes/no].*

## Timeline (UTC)

| Time | Event |
|---|---|
| | Fault planted (from the fault file) |
| | Detected: [which alert, or "no alert fired"; who saw what, where] |
| | Contained: [kill switch / rollback / halted queue, with command] |
| | Cause found: [replay method] |
| | Fixed: [commit] |

**Time to detect:** [planted → detected]. **Time to contain:** [detected → contained].

## What detected it

[The alert and its two signals, or that none fired and what was seen instead.]

## Sessions it touched

[From `python -m observability spans scope <source>` or by release, with session IDs.]

## Cause, and how it was reproduced

- Re-execution from a checkpoint: [command, result]
- Replay from recorded results: [command, `first_difference`]
- The method that reproduced it, and why: […]. Fix confirmed with it: [result].

## What worked, what did not

## Actions

| Action | Owner | Commit |
|---|---|---|
| [A fault no signal caught gets its alert or capture] | | |
