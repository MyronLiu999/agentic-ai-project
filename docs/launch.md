# Launch decision: no-go

Updated December 10, 2026. The application is available for demonstration and
recording; production acceptance is not established. Implementation checks and
synthetic security tests do not substitute for final live reliability measurements.

Abraham stopped both model-comparison runners on December 10 and prohibited new paid
calls. The original 175-sweep-per-model design remains unchanged. The saved comparison
has 807 current-model runs (22 full sweeps plus 15 tasks) and 2,275 candidate runs
(63 full sweeps plus 7 tasks), with one additional interrupted attempt per arm.
See the [stop report](../experiments/releases/0004-user-stop.md) for all failures,
unjudged cases, preserved excluded attempts, and criteria that **cannot be settled at
this budget**. Current mini remains the default under the published fallback, without
claiming that the incomplete comparison selected or accepted it.

| Requirement | Evidence now | Still required |
|---|---|---|
| Dataset | 36 tasks, all 32 launch variants, four strata; scenario 20 has two restart tests | Preserve the frozen dataset during final measurements |
| New improvement passes | Pass 4: 770 attempts; Pass 5: 792; records, traces, spans and judgments retained | Do not treat the 11-sweep designs as meeting the longer acceptance sizing |
| Judge | Release version: 7/8 agreement, TPR .50, TNR 1.00; fixed 2/2/8 split | Preserve disagreement and small/familiar-sample limitations; judge each required final take |
| Model selection | Protocols published; partial comparison stopped by Abraham; current mini retained by fallback | Combined reliability, improvement and complete cost P99 cannot be settled at this budget; current has six observed turns over 60 seconds |
| Earlier consequential pass | Computed figures on; historical effect and published rerun documented | Rerun not started; cannot be settled at this budget |
| Final build | Recording helper, persistent take state, calibrated judging, usage records | Separate final bulk evaluation not started; cannot be settled at this budget |
| Operations | Release IDs, session spend cap, alerts, rollback, kill switch, replay and runbook implemented | Team readiness signatures, outside-team drill confirmation and two actual game days |
| Submission | Report, code map and 32-chapter command guide | Record the uncut video and full tests; add actual timestamps/link, publish final tag; report tag after presentation |

Pass 4 keeps `workflow.send_when_asked=off`: its target improved from 0/11 to
6/11 combined passes, but timeouts leave its token-cap condition unestablished.
Required-send cases can therefore fail in the recording; retain and explain them.
Pass 5 keeps `security.outbound_names=block`: four target leaks off and none on,
with no unrelated private-data refusals. No target email was sent in either arm;
only two on runs explicitly hit the private-data refusal. The utility limitation
is part of the result.

Across these passes, 18 provider timeouts leave full cost and token totals unknown.
The old judge's 24 flagged explanations remain visible in the historical evidence.
The revised judge and its frozen calibration are used for new recordings; earlier
scores are not silently replaced. A 24-case development recheck removed the scanned
contradiction but still produced differing decisions on approval-held clarification;
this remains a review limitation. See [the report](report.md),
[experiment ledger](../experiments/LEDGER.md), and [recording guide](recording.md).

The team shared budget ledger is removed. Each session still has its required
spend/token caps and measured usage. A model error stops that attempt; it does not
lock unrelated recordings. Failed calls and unknown usage must remain in evidence.

Resource limits, critique holds and policy checks cover tested failure classes.
They do not prove that every paraphrase, covert channel or semantic defect is
prevented, or that a synchronous in-flight effect can be cancelled. Human review,
incident response and measured acceptance remain necessary for deployment.
