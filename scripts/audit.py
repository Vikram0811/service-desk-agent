"""Print the audit trail:  python -m scripts.audit"""
from app.db import SessionLocal, init_db
from app.models import AuditLog


def main() -> None:
    init_db()
    with SessionLocal() as db:
        for e in db.query(AuditLog).order_by(AuditLog.id):
            print(f"{e.id:>3} {e.ts:%H:%M:%S} {e.actor:<22} {e.event:<19} "
                  f"{e.tool or '-':<20} ticket={e.ticket_id}")


if __name__ == "__main__":
    main()
