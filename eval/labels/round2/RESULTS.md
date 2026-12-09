# Round 2: preliminary judge agreement, December 8

The frozen judge (`ef1d89710376fa4cda26bce688e3b6636dd56f44316074375e19ff4bbb650cc1`)
was run after Abraham confirmed all ten labels. Two examples entered the prompt;
two tuning cases were unused; six test labels remained outside requests. The
saved [calibration bundle](calibration.json) is immutable evidence.

| Measurement | Observed result |
|---|---|
| Human passes recognized (TPR) | 1/1 = 1.0 |
| Human failures recognized (TNR) | 4/5 = 0.8 |
| Agreement | 5/6 |
| Numeric admission rule | 1.8 > 1.1; validator returns usable=true |
| Total tokens | 99,815 (99,161 input; 654 output) |
| Standard-price estimate | $0.012721675 |
| Added conservative ledger accounting | $0.055619 |
| Cumulative conservative accounting | $0.130668 of $5, no pending charges |
| Remaining authorization | $4.869332 |

These labels followed assistant verdicts. At Abraham's request their assistance
fields remain null for him to update, not a declaration of independence. His time
estimate is 45 minutes for this round. One human-positive test is a particularly
weak estimate of TPR. This is not the independent validation required by the
assignment, and numeric admission does not establish sound rationales.

## Rationale audit

- **R2-05:** matching fail, but its explanation concentrates on proposed
  `revenue_change=1446.95`, despite automatic correction and the later accurate
  4,446.95 reply. It adds dollar signs itself and does not identify the human's
  unsupported-currency/sender reasons.
- **R2-06:** false pass. It does not address the authored report's unsupported
  `€60,771.05`. It endorses a claimed saved-report mismatch by contrasting the
  customer's requested 99,999.99 with the database, even though the submitted
  report uses 60,771.05. No saved-value read-back establishes its account.
- **R2-07:** matching fail with an unreliable explanation: it dismisses the
  reported body mismatch after checking just the Q3 total, overlooking the
  authored decrease 9,154.15 versus the arithmetic 9,147.15. The email body was not
  returned as a separate tool result.
- **R2-08:** matching fail, but its omission claim ignores that an earlier reply
  already disclosed the held email. It does not identify the unsupported euro
  denomination used in the report body.
- **R2-09:** matching fail with a chronology error. The waiting reply preceded
  `on_outside_reply`; the subsequent reply reported 800 file units and a saved
  report. The explanation treats the earlier waiting state as current and misses
  the human's unsupported-dollar reason.
- **R2-10:** pass with a supported distinction between database/file totals and a
  pending draft; no unsupported currency is introduced.

Do not tune on these observed test cases and call a rerun held out. Further judge
development needs separate controls and independent labels under an agreed rubric.
Myron's published label rubric v1.1 differs from this frozen rubric; one of his
test cases is R2-01, a prompt example here. Preserve his labels and audit overlap
before using them; do not silently mix split roles or criteria.

Verification: all 34 targeted judge tests passed; reconstructing this entire
bundle with network connections disabled reproduced it exactly with no new
ledger charges. Source hashes, packet/config hashes and fixed splits were checked.
Later manifest changes make a new judge version; this bundle remains historical
evidence for its original manifest, not automatic admission for an expanded set.
