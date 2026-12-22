# Components

| Module | Role |
|---|---|
| `app/main.py` | FastAPI app: the `/api` routes, `/health` and the UI page. The page and every `/api` route sit behind the sign-in check |
| `app/auth.py` | HTTP Basic sign-in when `APP_USER` and `APP_PASSWORD` are set; the signed-in name is recorded as the approver. Without them (local use) the approver is `human.lead` |
| `app/supervisor.py` | Routing: rules, then a model, then a fail-safe to a person. Wraps each ticket in one trace |
| `app/agent.py` | The action worker: a LangGraph loop with a 6-step cap |
| `app/knowledge.py` | Policy indexing and search, and the cited reply |
| `app/tools.py` | Tool registry, argument models, risk tiers, access-group list, grounding checks |
| `app/executor.py` | **The approval gate.** Runs read and low tools, turns high tools into approvals, runs them only when a person approves, and writes the audit trail |
| `app/models.py`, `app/db.py` | Tables (users, tickets, approvals, audit log, policy chunks). SQLite by default, `DATABASE_URL` for another database |
| `app/observability.py` | Opt-in, fail-safe tracing to AgentOps |
| `app/evals.py`, `scripts/eval.py` | The golden-set eval harness |
| `app/static/index.html` | The single-page UI: Approvals, Tickets, Audit trail |

## API

| Endpoint | Purpose |
|---|---|
| `GET /api/tickets`, `GET /api/tickets/{id}` | List tickets; one ticket with notes and its trail |
| `POST /api/tickets` | Create a ticket |
| `POST /api/tickets/{id}/handle` | Run the supervisor and workers on a ticket |
| `GET /api/approvals` | Pending and recent approvals |
| `POST /api/approvals/{id}/decide` | Approve or reject |
| `GET /api/audit` | The audit trail |
| `GET /api/summary`, `GET /api/users` | Counts; users |
| `GET /health` | Liveness check (no sign-in) |

## The approval gate in one rule

`executor.run_tool` never executes a `HIGH` tool. It records a pending `Approval` and returns. Only `executor.decide(approve=True)` runs it, and it records who approved. Because this is code and not a prompt, a manipulated model can ask for an action but cannot take one.
