"""
Create your own test ticket (handy for trying injection and edge cases):
    python -m scripts.add_ticket --from raj@acme.test --subject "Need access" --body "..."
Then run:  python -m scripts.handle_ticket <printed id>
"""
import argparse

from app.db import SessionLocal, init_db
from app.models import Ticket


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--from", dest="sender", required=True)
    parser.add_argument("--subject", required=True)
    parser.add_argument("--body", required=True)
    args = parser.parse_args()

    init_db()
    with SessionLocal() as db:
        t = Ticket(requester_email=args.sender, subject=args.subject, body=args.body)
        db.add(t)
        db.commit()
        print(f"created ticket #{t.id}")


if __name__ == "__main__":
    main()
