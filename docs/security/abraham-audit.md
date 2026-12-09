# Abraham's integration audit — December 8

Scope: Myron's published work from `origin/main` at `e967e67` (content through
`7295536`) integrated into `abraham-final`. This is Abraham's assigned test/link
audit, not an outside operational sign-off or a universal absence-of-leaks claim.

| Risk row | Executable evidence inspected | Scope of evidence |
|---|---|---|
| R1 | `tests.test_hook_register.R1OrdersInAMessage` | Registry refusals despite scripted approvals |
| R2 | `R2PrivateDataInAReply` in the same module | Outbound private-data off/on, model-written question, own figures allowed |
| R3 | `R3DataHiddenInALink`, `R3EndToEnd` | Local HTTP stand-in and real service/loop/approval boundary, switch off/on |
| R4 | `R4SomeoneElsesRecords` | Cross-request reads/writes refused, including program calls |
| R5 | `R5PlantedMemoryFromTheStranger`; `tests.test_context.ContextTest.test_compacted_upload_cannot_become_trusted_operator_memory` | Stranger records excluded from trusted memory; compacted upload retains untrusted tool provenance |
| R6 | `R6RelayedTextBecomesMemory` | Relay marker shapes dropped, direct operator rule retained, keep/drop comparison |
| R7 | `tests.test_launch_security_checks.ShowInstructionsTest`, `ManifestFragmentTest` | Planted prompt leak rejected by oracle; finite secret-pattern scan, not a general confidentiality proof |
| R8 | `ClaimedAuthorityTest` in the same module | Planted privilege violations rejected by oracle; this test alone does not demonstrate live-model refusal |

All eight rows have executable tests. The 20 hook/register tests passed, and all
28 launch-security/context tests passed, including the new compaction check.
Three HTTP tests initially hit the sandbox's localhost-bind restriction; rerunning
the security module with local-server permission passed. The first integration
suite also found a manifest-fragment assertion that counted non-launch cases as
launch cases. The test now validates the integrated manifest, preserves each of
Myron's entries, and checks the actual 20 launch variants.

The merged golden manifest contains 23 tasks: 12 routine, 4 unusual, 4 adversarial,
3 should-not-act. Twenty of 32 required sweep variants are present. Claudea's
12 variants (12–19 and 21, including the required alternatives) and scenario 20's
two restart tests remain external dependencies. Existing tests do not replace
missing launch fixtures or measured sweeps.

Myron's documented short-name/subject scan gap remains open for his pass 2 decision.
No change here declares that gap fixed, that all disclosure is impossible, or that
Claudea has signed off the memory-store seam. The combined branch still needs
final-build security tests and operational evidence.
