"""Human decision on a pending action:  python -m scripts.decide 1 --approve"""
import argparse

from app.db import SessionLocal, init_db
from app.executor import decide


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("approval_id", type=int)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--approve", action="store_true")
    group.add_argument("--reject", action="store_true")
    parser.add_argument("--by", default="human.lead")
    parser.add_argument("--note", default=None)
    args = parser.parse_args()

    init_db()
    with SessionLocal() as db:
        print(decide(db, args.approval_id, approve=args.approve, approver=args.by, note=args.note))


if __name__ == "__main__":
    main()
