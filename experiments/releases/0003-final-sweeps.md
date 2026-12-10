# Final-build measurement protocol

Use the selected model and the retained switch decisions after the published model
comparison and computed-figures rerun. Run all 36 tasks of the frozen Pass 5 manifest,
k=3, for 175 complete sweeps (6,300 runs). The current/candidate arm names in the YAML
are alternatives; run only the selected model. Collect on the executable revision to
be tagged `final`, with fresh sandbox state for every attempt. Keep every failure and
unknown usage entry; do not substitute a better take. No final arm has started.

The provisional bars, sizing, cost/latency limits and interval rules are unchanged
from the model-release protocol. Predict the selected configuration will retain the
observed security boundary, while semantic accuracy and requested-send completion
may still miss reliability bars. Report each stratum and scenario, approvals, model
calls, tokens, cost and turn latency; judge only the tasks requiring semantic review
with the frozen release judge. Report a no-go if acceptance remains unproved.

Publish this plan before measurement. After collection, change documentation and
evidence only; executable/model/switch changes require fresh final runs and takes.
