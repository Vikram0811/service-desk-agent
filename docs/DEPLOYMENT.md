# Deployment

Two ways to run the app today. Both need an OpenAI API key. Cloud hosting on Azure Container Apps is planned and **not yet done**.

## 1. Local (Python)

```bash
git clone https://github.com/Vikram0811/service-desk-agent.git
cd service-desk-agent
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # then put your key in .env
python -m scripts.seed_full                            # 30 users, 60 tickets
python -m scripts.index_policies                       # embed the 32 policies
uvicorn app.main:app --port 8100
```

Open http://127.0.0.1:8100. Run the offline tests (no API key needed) with `python -m pytest -q`.

## 2. Docker

```bash
docker build -t service-desk-agent .
docker run -d --name sd -p 8100:8000 --env-file .env -v sd-data:/data service-desk-agent
docker exec sd python -m scripts.seed_full
docker exec sd python -m scripts.index_policies
```

Open http://localhost:8100, and http://localhost:8100/health for a liveness check.

- **The key stays out of the image.** `.dockerignore` excludes `.env`, `*.db`, `evals/` and `tests/`. The key is passed at run time.
- **The database lives in `/data`** (`DATABASE_URL=sqlite:////data/servicedesk.db`). The `sd-data` volume keeps it across restarts. A fresh volume is empty, so run the two `docker exec` lines once.
- **Runs as a normal user, not root**, and has a health check on `/health`.
- **Tracing is off** in the image. See [AGENTOPS.md](../AGENTOPS.md).

To test the sign-in the cloud will use, add `-e APP_USER=admin -e APP_PASSWORD=<test-password>`. The page then answers `401` without credentials.

Clean up with `docker rm -f sd` and `docker volume rm sd-data`.

## Configuration

| Variable | Purpose | Default |
|---|---|---|
| `OPENAI_API_KEY` | Model and embedding calls | required |
| `LLM_MODEL` | Chat model | `gpt-4o-mini` |
| `DATABASE_URL` | Database | `sqlite:///servicedesk.db` (Docker: `/data/servicedesk.db`) |
| `APP_USER`, `APP_PASSWORD` | Turn on sign-in; the username is recorded as the approver | unset: no sign-in, approver `human.lead` |
| `AGENTOPS_URL` | Send traces to AgentOps | unset: tracing off |
| `AGENTOPS_TIMEOUT` | Seconds to wait for the trace server | `1.0` |

Set `APP_USER` and `APP_PASSWORD` for any deployment that is not on your own machine. Without them anyone who can reach the page can approve actions.

## Hosting caveats

- **SQLite means one instance.** Several replicas need Postgres through `DATABASE_URL`.
- **Basic sign-in is shared.** A real deployment would use single sign-on, so each approver is a named person.
- **Cost exposure.** Every ticket run calls OpenAI. Keep the app private or add rate limiting before sharing it.
