# AgentOps Tracing

The agent can send traces to the [AgentOps](https://github.com/Vikram0811/AgentOps) platform: one trace per ticket, with a span for each model call, retrieval and tool run, plus token counts and cost.

Tracing is **off by default**. It turns on only when `AGENTOPS_URL` is set and the `agentops-client` package is installed. If the server is down or the package is missing, the agent runs normally; tracing never breaks a request.

## Turn it on

```bash
# 1. Start the AgentOps server (in the AgentOps repo)
uvicorn app.main:app --reload --port 8123

# 2. Install the client (editable install from the AgentOps repo)
pip install -e "<path>/AgentOps/client"

# 3. Point the agent at it (in .env)
AGENTOPS_URL=http://127.0.0.1:8123
```

Run a ticket, then `agentops report --project service-desk-agent`.

## What is traced

| Trace or span | What it covers |
|---|---|
| `handle_ticket` (trace) | One ticket, end to end |
| `supervisor.route` | The routing decision: rule, model or fail-safe |
| `knowledge.answer`, `knowledge.retrieve`, `knowledge.generate` | Policy search and the cited reply |
| `action.run` | The action worker's whole loop |
| `agent.reason` | Each model call in the action worker, with tokens and cost |
| `tool.<name>` | Each tool call, for example `tool.reset_password`, with its tier and status |
| `approval_decision` (trace), `approval.decide` | A person approving or rejecting, and the tool that then runs |

Cost uses `gpt-4o-mini` rates in `app/observability.py`. Update them if you change `LLM_MODEL`.

## In Docker

`AGENTOPS_URL=http://127.0.0.1:8123` inside a container points at the container itself. To reach a server on your machine use `-e AGENTOPS_URL=http://host.docker.internal:8123`. The image does not include `agentops-client`, so tracing stays off unless you add it.
