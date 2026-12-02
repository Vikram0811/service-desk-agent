"""Run the whole system on one ticket (supervisor -> workers):  python -m scripts.handle_ticket 2"""
import argparse

from app.db import SessionLocal, init_db
from app.executor import risk_flags
from app.llm import make_embedder, make_llm
from app.models import Approval, Ticket
from app.supervisor import handle_ticket


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("ticket_id", type=int)
    args = parser.parse_args()

    init_db()
    with SessionLocal() as db:
        r = handle_ticket(db, args.ticket_id, make_llm(), make_embedder())
        t = db.get(Ticket, args.ticket_id)
        print(f"\nRoute: {r['route']}  (decided by {r['source']})  category={r['category']}")
        print(f"Reason: {r['reason']}")
        if r["knowledge"]:
            k = r["knowledge"]
            print(f"\nKnowledge worker: found={k['found']} sources={k['sources']}")
            print(f"Draft reply: {t.draft_reply or '(none)'}")
        if r["action"]:
            print(f"\nAction worker ({r['action']['steps']} steps): {r['action']['final']}")
            for aid in r["action"]["approvals"]:
                a = db.get(Approval, aid)
                print(f"  PENDING #{a.id}: {a.tool} {a.args}  flags={risk_flags(db, a)}")
        if r["escalated"]:
            print("\n>> ESCALATED TO A HUMAN")
        print(f"\nTicket status: {t.status}")
        print(f"Notes: {t.notes}\n")


if __name__ == "__main__":
    main()
