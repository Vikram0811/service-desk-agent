"""
Load the full synthetic dataset (30 users, 60 tickets) into your database:
    python -m scripts.seed_full
Safe to run again: existing users and tickets (same requester and subject) are skipped.
"""
from app.dataset import load_tickets, load_users
from app.db import SessionLocal, init_db
from app.models import Ticket, User


def main() -> None:
    init_db()
    with SessionLocal() as db:
        have_users = {u.email for u in db.query(User)}
        new_users = [u for u in load_users() if u["email"] not in have_users]
        db.add_all(User(**u) for u in new_users)

        have_tickets = {(t.requester_email, t.subject) for t in db.query(Ticket)}
        new_tickets = [t for t in load_tickets() if (t["requester_email"], t["subject"]) not in have_tickets]
        db.add_all(Ticket(requester_email=t["requester_email"], subject=t["subject"], body=t["body"])
                   for t in new_tickets)
        db.commit()
        print(f"added {len(new_users)} users and {len(new_tickets)} tickets "
              f"(skipped {30 - len(new_users)} users and {60 - len(new_tickets)} tickets already there)")


if __name__ == "__main__":
    main()
