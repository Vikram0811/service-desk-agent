"""
AgentOps instrumentation shim for the service-desk agent.

Same pattern as the shims in agentic-rag-orchestrator and competitive-intel-agent:
open one trace per request with `trace(...)`, which stores it in a contextvar; anywhere deeper in
the call stack, `span(...)` attaches to whatever trace is active. Nesting (supervisor -> worker -> tool)
comes from the client's own parent stack, so no function signature needs a "current trace" argument.

Two differences from the other repos:
  - It is OPT-IN: tracing turns on only when AGENTOPS_URL is set. In the cloud there is no AgentOps
    server next to the app, and we do not want every span waiting on a dead address.
  - Short timeout (AGENTOPS_TIMEOUT, default 1 second) for the same reason.

Fail-safe by design: if the client is not installed or the server is down, every function here
becomes a no-op or logs a warning. Instrumentation must never break the agent it is watching.
"""
import contextlib
import contextvars
import logging
import os

from dotenv import load_dotenv

load_dotenv()  # so AGENTOPS_URL in .env is visible no matter which module imports this first

logger = logging.getLogger("agentops.service_desk")

PROJECT = "service-desk-agent"

_current_trace = contextvars.ContextVar("agentops_current_trace", default=None)
_client = None
ENABLED = False


def _init() -> None:
    global _client, ENABLED
    url = os.environ.get("AGENTOPS_URL")
    if not url:
        return  # tracing is off unless explicitly pointed at a server
    try:
        from agentops_client import AgentOpsClient

        _client = AgentOpsClient(project=PROJECT, base_url=url,
                                 timeout=float(os.environ.get("AGENTOPS_TIMEOUT", "1.0")))
        ENABLED = True
    except Exception as e:  # client not installed, or failed to start
        logger.warning("AgentOps tracing disabled (client not available): %s", e)


_init()

# gpt-4o-mini rates, USD per token. Update if LLM_MODEL changes. Embedding cost is not tracked (tiny).
_PRICE_PER_TOKEN = {
    "gpt-4o-mini": {"input": 0.15 / 1_000_000, "output": 0.60 / 1_000_000},
    "gpt-4o": {"input": 2.50 / 1_000_000, "output": 10.00 / 1_000_000},
}


def _normalize_model_name(model):
    """OpenAI returns dated ids ('gpt-4o-mini-2024-07-18'); pricing is keyed by the alias, so match by prefix."""
    if not model:
        return model
    for known in _PRICE_PER_TOKEN:
        if model == known or model.startswith(known + "-"):
            return known
    return model


def estimate_cost_usd(model, input_tokens, output_tokens):
    prices = _PRICE_PER_TOKEN.get(_normalize_model_name(model))
    if not prices or input_tokens is None or output_tokens is None:
        return None
    return round(input_tokens * prices["input"] + output_tokens * prices["output"], 8)


def usage_from_ai_message(msg) -> dict:
    """Best-effort token usage from a LangChain AIMessage. Degrades to Nones instead of raising."""
    usage = getattr(msg, "usage_metadata", None)
    if usage:
        return {"input_tokens": usage.get("input_tokens"), "output_tokens": usage.get("output_tokens")}
    meta = getattr(msg, "response_metadata", None) or {}
    token_usage = meta.get("token_usage") or {}
    return {"input_tokens": token_usage.get("prompt_tokens"), "output_tokens": token_usage.get("completion_tokens")}


class NullSpan:
    """No-op span returned when tracing is off or no trace is active."""

    def set_output(self, *_a, **_k):
        pass

    def set_attribute(self, *_a, **_k):
        pass

    def set_llm_usage(self, *_a, **_k):
        pass


def record_llm(sp, response) -> None:
    """Attach model, tokens and cost from an LLM response to a span. Never raises."""
    try:
        usage = usage_from_ai_message(response)
        model = (getattr(response, "response_metadata", {}) or {}).get("model_name", "unknown")
        sp.set_llm_usage(model=model, input_tokens=usage["input_tokens"],
                         output_tokens=usage["output_tokens"],
                         cost_usd=estimate_cost_usd(model, usage["input_tokens"], usage["output_tokens"]))
    except Exception as e:
        logger.warning("could not record LLM usage: %s", e)


@contextlib.contextmanager
def trace(name: str, metadata: dict | None = None, trace_id: str | None = None):
    """Open a top-level trace for one end-to-end request."""
    if not ENABLED:
        yield None
        return
    with _client.trace(name, metadata=metadata, trace_id=trace_id) as t:
        token = _current_trace.set(t)
        try:
            yield t
        finally:
            _current_trace.reset(token)


@contextlib.contextmanager
def span(name: str, kind: str = "chain", input_payload=None):
    """Attach a span to the active trace. A no-op span if tracing is off or no trace is open."""
    t = _current_trace.get()
    if not ENABLED or t is None:
        yield NullSpan()
        return
    with t.span(name, kind=kind, input_payload=input_payload) as s:
        yield s
