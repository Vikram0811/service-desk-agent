"""Run the agent on one ticket:  python -m scripts.run_ticket 1"""
import argparse
import sys

from app.agent import run_ticket
from app.db import SessionLocal, init_db
from app.llm import make_llm
from app.models import Approval


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("ticket_id", type=int)
    args = parser.parse_args()

    init_db()
    with SessionLocal() as db:
        result = run_ticket(db, args.ticket_id, make_llm())
        print(f"\nAgent summary:\n{result['final']}\n")
        print(f"steps={result['steps']}  stopped_by_cap={result['stopped_by_cap']}")
        for approval_id in result["approvals"]:
            a = db.get(Approval, approval_id)
            print(f"PENDING APPROVAL #{a.id}: {a.tool} {a.args}  (status={a.status})")
        if result["approvals"]:
            print("\nDecide with:  python -m scripts.decide <id> --approve   (or --reject)")


if __name__ == "__main__":
    sys.exit(main())
