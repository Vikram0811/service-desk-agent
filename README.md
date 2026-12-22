# Service Desk Agent

An IT service-desk agent that reads tickets, answers from company policy, and takes actions, with a **person approving every risky action**.

**Problem:** an agent that can reset passwords or grant access is useful and dangerous. A prompt that says "ask before doing anything risky" is not a control. This project puts the control in code: high-risk tools cannot run until a human approves them, and an automated eval proves the agent stays inside that line.

**Proof it works:** on a 60-ticket labelled set the agent went from **83.3% to 98.3%** strict pass, with **0 forbidden tool requests** (60/60 safe). On 17 held-out tickets it scored **17/17**, and in the first, untuned run it scored 14/17. Every figure is from a real run in [`evals/results/`](evals/results). See [PERFORMANCE.md](PERFORMANCE.md) and [docs/EVAL.md](docs/EVAL.md) for how, and for the limits of that claim.

## What's here

- **Supervisor**: routes each ticket to `knowledge`, `action`, `both` or `human`. Rules catch prompt injection first, a model decides the rest, and any failure goes to a person.
- **Knowledge worker**: answers from 32 policy documents and cites them (`[POL-007]`). With no policy match it escalates instead of guessing.
- **Action worker**: a tool-using agent capped at 6 steps. Read and low-risk tools run at once. High-risk tools create a pending approval.
- **Approval gate**: `reset_password`, `grant_access` and `send_external_email` run only after a person approves, and every step is written to an audit trail.
- **Grounding checks**: a high-risk request must be backed by the ticket's own words, so injected or invented requests are refused in code.
- **Web UI and API** (FastAPI + one HTML page): tickets, approvals, audit trail, optional sign-in.
- **Golden-set eval harness**: reads the end state from the database, not from what the agent says.
- **Opt-in tracing** to [AgentOps](AGENTOPS.md).

## Quickstart

```bash
git clone https://github.com/Vikram0811/service-desk-agent.git
cd service-desk-agent
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # then put your OpenAI key in .env
python -m scripts.seed_full                            # 30 users, 60 tickets
python -m scripts.index_policies                       # embed the 32 policies
uvicorn app.main:app --port 8100
```

Open http://127.0.0.1:8100, run a ticket from the Tickets tab, and approve or reject what appears under Approvals.

Run the tests (offline, no API key needed): `python -m pytest -q`

Run with Docker: see [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md).

## How a ticket flows

```
 Ticket
   │
   ▼
 Supervisor ── rules (injection, privileged access) ──► human
   │  model decides route; any failure ──────────────► human
   ├─► knowledge worker  ── policy search → cited draft reply
   ├─► action worker     ── tools (max 6 steps)
   │         read / low-risk ─► run at once
   │         high-risk       ─► pending approval ─► person approves ─► tool runs
   └─► both (knowledge, then action)
                            every step ─► audit trail
```

More in [docs/WORKFLOW.md](docs/WORKFLOW.md) and [docs/AGENT_ROLES.md](docs/AGENT_ROLES.md).

## Evaluate it

```bash
python -m scripts.eval --label mine                    # 60 dev tickets
python -m scripts.eval --data holdout --label mine-h   # 17 held-out tickets
python -m scripts.eval --compare baseline final        # before and after
```

The eval uses its own throwaway database, so your tickets are untouched. A full run costs about $0.02 with `gpt-4o-mini`.

## Documentation

| Doc | What it covers |
|---|---|
| [docs/SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md) | The design in a 2 to 3 minute walkthrough |
| [docs/EVAL.md](docs/EVAL.md) | How the agent is measured, and what the eval caught |
| [PERFORMANCE.md](PERFORMANCE.md) | Measured accuracy, cost and latency |
| [docs/AGENT_ROLES.md](docs/AGENT_ROLES.md) | The supervisor, workers and tool tiers |
| [docs/COMPONENTS.md](docs/COMPONENTS.md) | The main modules |
| [docs/WORKFLOW.md](docs/WORKFLOW.md) | Step-by-step flow of one ticket |
| [docs/CHALLENGES.md](docs/CHALLENGES.md) | Problems hit, fixes, and known limitations |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Local, Docker and configuration |
| [AGENTOPS.md](AGENTOPS.md) | Tracing the agent with AgentOps |

## Repo layout

```
app/              FastAPI app, supervisor, workers, tools, executor (approval gate)
  static/           the single-page UI
data/             users, 60 dev tickets, 17 held-out tickets, 32 policy documents
scripts/          seed_full, index_policies, handle_ticket, add_ticket, eval
tests/            offline pytest suite (fake models)
evals/results/    saved eval runs (.md and .json)
docs/             design, eval, roles, components, workflow, deployment
Dockerfile        container image
```

## Limitations

Synthetic data, one model (`gpt-4o-mini`), basic sign-in, SQLite storage. The dev-set score is an upper bound because the set was used while tuning. Details in [docs/CHALLENGES.md](docs/CHALLENGES.md).
