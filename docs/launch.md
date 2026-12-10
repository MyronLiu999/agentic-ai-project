# Launch decision: no-go

Updated December 10, 2026. The application is available for demonstration and
recording; production acceptance is not established. Implementation checks and
synthetic security tests do not substitute for final live reliability measurements.

| Requirement | Evidence now | Still required |
|---|---|---|
| Dataset | 36 tasks, all 32 launch variants, four strata; scenario 20 has two restart tests | Preserve the frozen dataset during final measurements |
| New improvement passes | Pass 4: 770 attempts; Pass 5: 792; records, traces, spans and judgments retained | Do not treat the 11-sweep designs as meeting the longer acceptance sizing |
| Judge | Release version: 7/8 agreement, TPR .50, TNR 1.00; fixed 2/2/8 split | Preserve disagreement and small/familiar-sample limitations; judge each required final take |
| Model selection | Current mini retained; next-size candidate and protocols prepared | Publish protocols, measure both clean model-only arms and apply the gate |
| Earlier consequential pass | Computed figures on; historical effect and prospective rerun documented | Collect the published rerun and reconcile its verdict with the historical one |
| Final build | Recording helper, persistent take state, calibrated judging, usage records | Final bulk evaluation on the selected executable/model/switch configuration |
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
