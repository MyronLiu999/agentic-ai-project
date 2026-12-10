# Scenario request form

The user selected a browser form for preparing demo scenarios and requested work on a separate branch from main. The agreed flow is: choose a preset, edit the distributor, quarter, question and CSV, then create a fresh request.

The Requests page will link to New scenario. The form will reuse the nine existing synthetic CSV scenarios and offer a custom option. CSV is editable text; a separate file-upload feature is not needed for this change. Distributor contacts come from the existing database. Creation saves the request, its attachment and an incoming distributor message, then opens the request page. That page will explain the new status and offer Ask the analyst, which uses the existing console prefill and requires the operator to send it.

Each submission uses a fresh SYN thread/request ID and leaves earlier requests, reports and sends untouched. Preparing inputs makes no model call and creates no report, chart, draft or outgoing message. This remains a local demonstration interface, not an authenticated distributor portal or an evaluation runner.

Approaches: a short CLI helper reduces typing but keeps preparation in the terminal; the selected browser form fits the user's live-demo workflow. A full distributor portal would add authentication and delivery concerns outside this task.

Use the existing FastAPI/Jinja forms and sandbox modules with no new dependencies. Keep app imports of the agent limited to agent.service. Validate distributor, YYYYQ1–YYYYQ4 quarter, a nonblank question (at most 4,000 characters), a plain .csv filename (at most 120 characters), and CSV text at most 20,000 characters, matching the existing upload reader. Empty or malformed CSV observations remain valid scenario inputs. Show validation errors with the entered values intact.

Review refinements: normalize browser line endings before measuring multiline text; also limit filenames to 255 UTF-8 bytes for portable storage. Reserve a request ID with INSERT rather than replacement, publish the row after attachment/message setup, and remove its attachment on a setup write error. Failed setup returns the filled form. The request-page handoff describes a report or reply, since refusal and clarification presets need not produce reports.

Evidence: request, attachment and thread agree after POST; repeated submissions have distinct IDs; earlier artifacts are unchanged; invalid metadata creates no request; scenario creation and opening the analyst console perform no model calls. All existing product tests and the project checks remain green. The user will restart and operate the UI themselves.

Final verification: the focused scenario/product/UI-data suite passes 26 tests, and `make check` passes all four checks. The full offline suite ran 976 tests with four failures and fourteen errors, all in `tests.test_eval_pass_live`; the exact same failing cases reproduce on an archived unchanged main revision (`a84620b`). Those older protocols require `gpt-4o-mini`, while current settings select GPT-4o. No model setting or evaluation protocol was changed. TestClient verifies form rendering and saved state; live model behavior and browser layout were not exercised for this feature.
