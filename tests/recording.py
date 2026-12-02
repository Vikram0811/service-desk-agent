"""A stand-in for AgentOpsClient that records traces and spans in memory, so tests can inspect them."""
import contextlib


class _Span:
    def __init__(self, rec):
        self.rec = rec

    def set_output(self, output):
        self.rec["output"] = output

    def set_attribute(self, key, value):
        self.rec["attrs"][key] = value

    def set_llm_usage(self, **kw):
        self.rec["llm"] = kw


class _Trace:
    def __init__(self, client):
        self.client = client

    @contextlib.contextmanager
    def span(self, name, kind="chain", input_payload=None):
        c = self.client
        rec = {"id": len(c.spans), "name": name, "kind": kind, "input": input_payload,
               "parent": c.stack[-1] if c.stack else None, "attrs": {}, "llm": None, "output": None}
        c.spans.append(rec)
        c.stack.append(rec["id"])
        try:
            yield _Span(rec)
        finally:
            c.stack.pop()


class RecordingClient:
    def __init__(self):
        self.traces, self.spans, self.stack = [], [], []

    @contextlib.contextmanager
    def trace(self, name, metadata=None, trace_id=None):
        self.traces.append({"name": name, "metadata": metadata})
        yield _Trace(self)

    def named(self, name):
        return [s for s in self.spans if s["name"] == name]

    def one(self, name):
        found = self.named(name)
        assert len(found) == 1, f"expected one span named {name}, found {len(found)}"
        return found[0]
