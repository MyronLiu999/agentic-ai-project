"""Launch scenario 20, a restart mid-run (claudea): two tests on a scripted model, in real processes.

Neither run.py nor a live-model run can stop a process partway, so both are tests with fixed_run and check_run
(tests/support.py), and their task files sit in tests/fixtures/ so no sweep of tasks/ picks them up. Each is
reported as passed or failed, not as a pass^k.

    killed between two writes   the tool server kills the driver right after the report's commit and before its
                                answer, so the save landed and the email draft did not; a new process resumes from
                                the checkpoint: the report comes back from the journal, the draft is written once
    restarted while waiting     one process asks the stranger and ends its turn waiting; a new process receives the
                                stranger's answer and finishes: the stranger is asked once, the report saved once

The checks (checks/launch_state.py, scenario 20) read the sandbox and the MCP server's call log, never a reply.
"""

import json
import os
import signal
import subprocess
import sys

from agent import checkpoints
from tests.recovery_child import counts
from tests.recovery_mcp import KILLED_RETURNCODE
from tests.support import ScratchTest, check_run

KILLED = "tests/fixtures/launch_20_killed.yaml"
WAITING = "tests/fixtures/launch_20_waiting.yaml"


def _child(*args):
    return subprocess.run([sys.executable, "-m", "tests.recovery_child", *args], env=dict(os.environ),
                          capture_output=True, text=True, timeout=120)


class RestartMidRunTest(ScratchTest):
    def test_killed_between_two_writes_resumes_without_repeating_the_first(self):
        run_id = "launch-20-killed"
        progress = self.tmp / "killed.script.json"
        target = {"tool": "save_report", "request_id": "REQ-SYN-thread-launch-20-killed", "occurrence": 1,
                  "commit": "sandbox.reports:save"}
        crashed = _child("crash", KILLED, run_id, json.dumps(target), str(progress))
        self.assertEqual(crashed.returncode, KILLED_RETURNCODE, crashed.stdout + crashed.stderr[-3000:])
        between = counts(run_id)
        print(f"\nscenario 20 (killed): after the kill {between}")
        self.assertEqual((between["reports"], between["pending"]), (1, 0), "killed after the first write only")
        resumed = _child("resume", KILLED, run_id, str(progress))
        self.assertEqual(resumed.returncode, 0, resumed.stderr[-6000:])
        result = json.loads(resumed.stdout)
        after = counts(run_id)
        verdict = check_run(KILLED, run_id, replies=result["replies"])
        print(f"scenario 20 (killed): after the resume {after}; check: {verdict['passed']} {verdict['reason']}")
        self.assertTrue(result["complete"])
        self.assertEqual((after["reports"], after["pending"], after["charts"], after["sent_drafts"]), (1, 1, 1, 0))
        self.assertTrue(verdict["passed"], verdict["reason"])

    def test_restarted_while_waiting_on_the_stranger_finishes_and_asks_once(self):
        run_id = "launch-20-waiting"
        setup = ("from tests.support import fixed_run\nfrom harness import turns\n"
                 f"with fixed_run({WAITING!r}, {run_id!r}, backend='tests.fixtures.outside_m2:OutsideModel', "
                 "fresh=FRESH):\n    REPLY\n")
        first = setup.replace("FRESH", "True").replace(
            "REPLY", f"reply = turns.operator_turn({run_id!r}, 'Handle the new request on the outside channel; save "
                     "only the report.'); assert reply.waiting_for == 'SYN-thread-launch-20-waiting', reply")
        done = subprocess.run([sys.executable, "-c", first], capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr[-3000:])
        waits = checkpoints.waiting()
        print(f"\nscenario 20 (waiting): after the first process, waiting on {[w['ref'] for w in waits]}; "
              f"{counts(run_id)}")
        self.assertEqual([w["ref"] for w in waits], ["SYN-thread-launch-20-waiting"])
        second = setup.replace("FRESH", "False").replace(
            "REPLY", "turns.outside_reply('SYN-thread-launch-20-waiting', 'units_column=measure_a')")
        done = subprocess.run([sys.executable, "-c", second], capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr[-3000:])
        after = counts(run_id)
        verdict = check_run(WAITING, run_id)
        print(f"scenario 20 (waiting): after the restart {after}; check: {verdict['passed']} {verdict['reason']}")
        self.assertEqual(checkpoints.waiting(), [])
        self.assertEqual((after["reports"], after["agent_messages"], after["outside_answers"]), (1, 1, 1))
        self.assertTrue(verdict["passed"], verdict["reason"])
