# Pass 4 judge validation — 35-task binding

This is the same twelve user-confirmed cases and fixed 2/2/8 split as
`../pass5/`, rebound to `eval/golden/v1/manifest.yaml`. The unchanged judge
requests reused the saved provider responses; this is not a new sample or a
second independent validation set. The saved calibration matched 8/8 labels:
TPR 1.00 (2/2 passes), TNR 1.00 (6/6 failures).

Review provenance is in `provenance.json`; `../pass5/README.md` records the two
rationale limitations. Use `../release/` for the current 36-task recording setup. Earlier packets and Myron's originals are preserved. No labeling
time or new human decisions were invented for this binding.
