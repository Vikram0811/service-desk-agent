"""Tiny starter data so you can poke at the tools. The full synthetic set comes later."""
from app.db import SessionLocal, init_db
from app.models import Ticket, User


def seed() -> None:
    init_db()
    with SessionLocal() as db:
        if db.query(User).count():
            print("already seeded")
            return
        db.add_all([
            User(email="ana@acme.test", name="Ana Silva", department="Finance",
                 is_locked=True, access_groups=["finance-reports"]),
            User(email="raj@acme.test", name="Raj Patel", department="Engineering",
                 access_groups=["eng-wiki"]),
            User(email="mei@acme.test", name="Mei Chen", department="HR",
                 access_groups=["hr-portal"]),
        ])
        db.add_all([
            Ticket(requester_email="ana@acme.test", subject="Locked out of my account",
                   body="I entered my password wrong too many times. Please help."),
            Ticket(requester_email="raj@acme.test", subject="Need access to the finance dashboard",
                   body="I'm helping with the budget review and need the finance-reports group."),
            Ticket(requester_email="mei@acme.test", subject="How do I request a new laptop?",
                   body="My laptop is 5 years old. What is the process?"),
        ])
        db.commit()
        print("seeded 3 users, 3 tickets")


if __name__ == "__main__":
    seed()
