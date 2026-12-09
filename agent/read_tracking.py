"""Record observable read consumers without changing tool-result payloads."""
from contextlib import contextmanager
from contextvars import ContextVar

from harness import runtime
from harness.client import tool_result

_enabled = ContextVar("read_tracking", default=False)


@contextmanager
def tracking(enabled=True):
    token = _enabled.set(enabled)
    try:
        yield
    finally:
        _enabled.reset(token)


def enabled():
    return _enabled.get()


class ReadOutput(dict):
    """An ordinary JSON object with an internal, non-serialized trace identity."""
    def __init__(self, output, read_id):
        super().__init__(output)
        self.read_id = read_id


def consume(output, purpose, *, trace=None):
    consume_id(getattr(output, "read_id", None), purpose, trace=trace)


def consume_id(read_id, purpose, *, trace=None):
    if read_id:
        (trace or runtime.trace()).event("read_consumption", version=2, read_id=read_id,
                                        consumer={"kind": "code", "name": purpose})


def result_block(call, result):
    """Keep source identity through pending-result checkpoints, outside the model text."""
    import json
    block = tool_result(call, json.dumps(result), is_error=result["is_error"])
    read_id = getattr(result.get("output"), "read_id", None)
    if read_id:
        block["_read_id"] = read_id
    return block


def provider_messages(messages):
    """Only strip our tool-result annotation; preserve all provider content verbatim."""
    return [{**message, "content": [
                {k: v for k, v in block.items() if k != "_read_id"}
                if isinstance(block, dict) and block.get("type") == "tool_result" else block
                for block in message["content"]]}
            if isinstance(message.get("content"), list) else message for message in messages]


def model_consumed(messages, purpose, trace):
    """Called only after the provider returns for the final, admitted message list."""
    seen = set()
    for message in messages:
        if message.get("role") != "user" or not isinstance(message.get("content"), list):
            continue
        for block in message["content"]:
            rid = block.get("_read_id") if isinstance(block, dict) and block.get("type") == "tool_result" else None
            if rid and rid not in seen:
                seen.add(rid)
                trace.event("read_consumption", version=2, read_id=rid,
                            consumer={"kind": "model_input", "name": purpose})
