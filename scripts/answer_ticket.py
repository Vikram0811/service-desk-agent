"""Knowledge worker on one ticket (saves a DRAFT reply, never sends):  python -m scripts.answer_ticket 3"""
import argparse

from app.db import SessionLocal, init_db
from app.knowledge import answer_ticket
from app.llm import make_embedder, make_llm
from app.models import Ticket


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("ticket_id", type=int)
    args = parser.parse_args()

    init_db()
    with SessionLocal() as db:
        r = answer_ticket(db, args.ticket_id, make_llm(), make_embedder())
        t = db.get(Ticket, args.ticket_id)
        print(f"\nfound={r['found']}  sources={r['sources']}  ({r['reason']})")
        print(f"\nDraft reply saved on ticket:\n{t.draft_reply or '(none: needs human review)'}\n")
        print(f"Notes: {t.notes}")


if __name__ == "__main__":
    main()
