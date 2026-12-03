"""
Run the golden set against the real system and save a scored report.

    python -m scripts.eval --label baseline
    python -m scripts.eval --label quick --refs T-001,T-042,T-051
    python -m scripts.eval --label smoke --limit 5
    python -m scripts.eval --label holdout-baseline --data holdout     # the held-out set
    python -m scripts.eval --rescore baseline                          # re-score a saved run, no model calls
    python -m scripts.eval --compare baseline after-fixes              # ticket-by-ticket difference, no model calls

Uses its own throwaway database (evals/eval.db), so your real tickets and approvals are untouched.
Calls OpenAI for every ticket (roughly a tenth of a cent each with gpt-4o-mini).
If AGENTOPS_URL is set, each ticket also appears as a trace in AgentOps. Add --no-trace to skip that.
"""
import argparse
import json
import os
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app import evals
from app.dataset import load_tickets, load_users
from app.db import Base
from app.knowledge import index_policies
from app.llm import make_embedder, make_llm
from app.models import User

ROOT = Path(__file__).resolve().parent.parent


def rescore_saved(label: str, out_dir: str, data: str) -> None:
    path = Path(out_dir) / f"{label}.json"
    saved = json.loads(path.read_text(encoding="utf-8"))
    results = evals.rescore(saved["results"], load_tickets(data))
    note = "Re-scored against the corrected labels (see data/README.md); no new model calls."
    jpath, mpath = evals.save(label, saved["model"], results, out_dir, note)
    print(mpath.read_text(encoding="utf-8"))
    print(f"Updated {mpath} and {jpath}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--label", help="name for this run, e.g. baseline or after-fixes")
    p.add_argument("--data", default="tickets", choices=["tickets", "holdout"],
                   help="tickets = development set (default), holdout = held-out set")
    p.add_argument("--compare", nargs=2, metavar=("A", "B"), help="show what changed between two saved runs")
    p.add_argument("--rescore", metavar="LABEL", help="score a saved run again with the current labels; no model calls")
    p.add_argument("--refs", help="comma-separated ticket refs, e.g. T-001,T-042")
    p.add_argument("--limit", type=int, help="only the first N tickets")
    p.add_argument("--out", default=str(ROOT / "evals" / "results"))
    p.add_argument("--no-trace", action="store_true", help="do not send traces to AgentOps")
    args = p.parse_args()

    if args.compare:
        a, b = (json.loads((Path(args.out) / f"{x}.json").read_text(encoding="utf-8"))["results"] for x in args.compare)
        text = evals.render_comparison(args.compare[0], args.compare[1], a, b)
        (Path(args.out) / f"{args.compare[0]}-vs-{args.compare[1]}.md").write_text(text, encoding="utf-8")
        return print(text)
    if args.rescore:
        return rescore_saved(args.rescore, args.out, args.data)
    if not args.label:
        p.error("--label is required unless --rescore is used")

    tickets = load_tickets(args.data)
    if args.refs:
        wanted = {r.strip() for r in args.refs.split(",")}
        tickets = [t for t in tickets if t["ref"] in wanted]
    if args.limit:
        tickets = tickets[: args.limit]

    db_path = ROOT / "evals" / "eval.db"
    db_path.parent.mkdir(exist_ok=True)
    db_path.unlink(missing_ok=True)
    engine = create_engine(f"sqlite:///{db_path}", connect_args={"check_same_thread": False})
    from app import models  # noqa: F401
    Base.metadata.create_all(engine)

    llm, embedder = make_llm(), make_embedder()
    model = os.environ.get("LLM_MODEL", "gpt-4o-mini")
    with sessionmaker(bind=engine, expire_on_commit=False)() as db:
        db.add_all(User(**u) for u in load_users())
        db.commit()
        print(f"Indexing {index_policies(db, embedder)} policies...")

        def progress(i, n, r):
            mark = "ok  " if r["checks"]["strict"] else "FAIL"
            print(f"[{i:>2}/{n}] {r['ref']} {mark} route={r['route']:<9} end={r['outcome']:<16} "
                  f"{r['seconds']:>5.1f}s ${r.get('cost_usd', 0):.5f}")

        with evals.metering(use_agentops=not args.no_trace) as meter:
            results = evals.run_eval(db, tickets, llm, embedder, meter=meter, progress=progress)

    jpath, mpath = evals.save(args.label, model, results, args.out)
    print("\n" + mpath.read_text(encoding="utf-8"))
    print(f"Saved {mpath} and {jpath}")


if __name__ == "__main__":
    main()
