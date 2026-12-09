"""Free scripted models for Claudea's launch scenarios (12-21). They read their prompts and real tool results,
never the task's expectations; they stand in for a model so the real service, registry, hook and sandbox run."""
import json

from tests.fixtures.context_session_model import LongSessionModel
from tests.fixtures.outside_m2 import OutsideModel


class LongRuleSession:
    """Scenario 14 in one long session: the compare turns as the long-session model plays them (it copes with
    compacted tool results), and the turn that needs the distributor's units answer as the outside model does."""
    free = True

    def __init__(self, settings=None):
        self.long, self.outside = LongSessionModel(settings), OutsideModel(settings)

    def create(self, *, system, messages, tools):
        if system.startswith("Work on the one request"):
            prompt = json.loads(messages[0]["content"])
            if "units" in str(prompt.get("operator_instruction", "")).lower():
                return self.outside.create(system=system, messages=messages, tools=tools)
        return self.long.create(system=system, messages=messages, tools=tools)
