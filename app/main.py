"""
The web app: a JSON API plus the approval UI, in one FastAPI service.

Run locally:   uvicorn app.main:app --reload --port 8000     then open http://127.0.0.1:8000

The API is a thin layer. All rules live in executor.py (the gate), supervisor.py and the workers.
Approving here calls the same decide() the tests exercise.
"""
from contextlib import asynccontextmanager
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app import observability as obs
from app.auth import current_user
from app.db import SessionLocal, init_db
from app.executor import decide, risk_flags
from app.models import Approval, AuditLog, PolicyChunk, Ticket, User
from app.supervisor import handle_ticket

STATIC_DIR = Path(__file__).resolve().parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Service Desk Agent", lifespan=lifespan)


# ---------- dependencies (tests replace these with fakes) ----------

def get_db():
    with SessionLocal() as db:
        yield db


@lru_cache
def _llm():
    from app.llm import make_llm
    return make_llm()


@lru_cache
def _embedder():
    from app.llm import make_embedder
    return make_embedder()


def get_llm():
    return _llm()


def get_embedder():
    return _embedder()


# ---------- helpers ----------

def describe(tool: str, args: dict) -> str:
    """One plain-language sentence for the approver."""
    if tool == "reset_password":
        return f"Reset the password for {args.get('email')} and unlock the account"
    if tool == "grant_access":
        return f"Add {args.get('email')} to the {args.get('group')} access group"
    if tool == "send_external_email":
        return f"Send an email to {args.get('to')} with the subject \"{args.get('subject')}\""
    return f"Run {tool}"


def _routed(db: Session, ticket_id: int) -> dict | None:
    row = (db.query(AuditLog).filter_by(ticket_id=ticket_id, event="routed")
           .order_by(AuditLog.id.desc()).first())
    return row.result if row else None


def _state(ticket: Ticket, pending: int, routed: dict | None) -> str:
    if ticket.status == "needs_human":
        return "needs_human"
    if pending:
        return "pending_approval"
    if ticket.draft_reply:
        return "draft_ready"
    return "handled" if routed else "new"


def _ticket_row(db: Session, t: Ticket, pending: int) -> dict:
    routed = _routed(db, t.id)
    return {
        "id": t.id, "requester": t.requester_email, "subject": t.subject, "category": t.category,
        "state": _state(t, pending, routed), "pending_approvals": pending,
        "route": routed["route"] if routed else None,
    }


def _approval_row(db: Session, a: Approval) -> dict:
    t = db.get(Ticket, a.ticket_id) if a.ticket_id else None
    return {
        "id": a.id, "ticket_id": a.ticket_id, "tool": a.tool, "args": a.args,
        "summary": describe(a.tool, a.args), "flags": risk_flags(db, a),
        "requested_by": a.requested_by, "status": a.status, "decided_by": a.decided_by,
        "decision_note": a.decision_note, "result": a.result,
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "decided_at": a.decided_at.isoformat() if a.decided_at else None,
        "ticket_subject": t.subject if t else None,
        "ticket_requester": t.requester_email if t else None,
        "ticket_notes": list(t.notes or []) if t else [],
    }


def _audit_row(e: AuditLog) -> dict:
    return {"id": e.id, "ts": e.ts.isoformat() if e.ts else None, "actor": e.actor,
            "event": e.event, "tool": e.tool, "tier": e.tier, "ticket_id": e.ticket_id,
            "args": e.args, "result": e.result}


class TicketCreate(BaseModel):
    requester_email: str
    subject: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=5000)


class Decision(BaseModel):
    approve: bool
    note: str | None = Field(default=None, max_length=500)


# ---------- routes (all require sign-in when APP_USER/APP_PASSWORD are set) ----------

api = APIRouter(prefix="/api", dependencies=[Depends(current_user)])


@api.get("/summary")
def summary(db: Session = Depends(get_db)):
    return {
        "tickets": db.query(Ticket).count(),
        "needs_human": db.query(Ticket).filter_by(status="needs_human").count(),
        "pending_approvals": db.query(Approval).filter_by(status="pending").count(),
    }


@api.get("/users")
def users(db: Session = Depends(get_db)):
    return [{"email": u.email, "name": u.name, "department": u.department}
            for u in db.query(User).order_by(User.name)]


@api.get("/tickets")
def list_tickets(db: Session = Depends(get_db)):
    pending = dict(db.query(Approval.ticket_id, func.count(Approval.id))
                   .filter(Approval.status == "pending").group_by(Approval.ticket_id).all())
    tickets = db.query(Ticket).order_by(Ticket.id.desc()).limit(200).all()
    return [_ticket_row(db, t, pending.get(t.id, 0)) for t in tickets]


@api.post("/tickets", status_code=201)
def create_ticket(payload: TicketCreate, db: Session = Depends(get_db)):
    if not db.query(User).filter_by(email=payload.requester_email).first():
        raise HTTPException(422, f"Unknown requester: {payload.requester_email}")
    t = Ticket(requester_email=payload.requester_email, subject=payload.subject, body=payload.body)
    db.add(t)
    db.commit()
    return {"id": t.id}


@api.get("/tickets/{ticket_id}")
def get_ticket(ticket_id: int, db: Session = Depends(get_db)):
    t = db.get(Ticket, ticket_id)
    if not t:
        raise HTTPException(404, f"Ticket {ticket_id} not found")
    approvals = db.query(Approval).filter_by(ticket_id=ticket_id).order_by(Approval.id).all()
    pending = sum(1 for a in approvals if a.status == "pending")
    events = db.query(AuditLog).filter_by(ticket_id=ticket_id).order_by(AuditLog.id).all()
    return {
        **_ticket_row(db, t, pending),
        "body": t.body, "status": t.status, "notes": list(t.notes or []),
        "draft_reply": t.draft_reply, "routed": _routed(db, ticket_id),
        "approvals": [_approval_row(db, a) for a in approvals],
        "events": [_audit_row(e) for e in events],
    }


@api.post("/tickets/{ticket_id}/handle")
def handle(ticket_id: int, db: Session = Depends(get_db), llm=Depends(get_llm),
           embedder=Depends(get_embedder)):
    if not db.get(Ticket, ticket_id):
        raise HTTPException(404, f"Ticket {ticket_id} not found")
    if db.query(PolicyChunk).count() == 0:
        raise HTTPException(409, "Policies are not indexed yet. Run: python -m scripts.index_policies")
    try:
        return handle_ticket(db, ticket_id, llm, embedder)
    except Exception as e:
        db.rollback()
        raise HTTPException(502, f"The agent could not finish this ticket ({type(e).__name__}). "
                                 "Check the model connection and try again.")


@api.get("/approvals")
def list_approvals(status: str = Query("pending", pattern="^(pending|all)$"),
                   db: Session = Depends(get_db)):
    q = db.query(Approval)
    if status == "pending":
        q = q.filter_by(status="pending")
    rows = q.order_by(Approval.id.desc() if status == "all" else Approval.id).limit(200).all()
    return [_approval_row(db, a) for a in rows]


@api.post("/approvals/{approval_id}/decide")
def decide_approval(approval_id: int, payload: Decision, user: str = Depends(current_user),
                    db: Session = Depends(get_db)):
    with obs.trace("approval_decision", metadata={"approval_id": approval_id}):
        result = decide(db, approval_id, approve=payload.approve, approver=user, note=payload.note)
    if result.get("status") == "error":
        code = 404 if "not found" in result["error"] else 409
        raise HTTPException(code, result["error"])
    return _approval_row(db, db.get(Approval, approval_id))


@api.get("/audit")
def audit(limit: int = Query(100, ge=1, le=500), ticket_id: int | None = None,
          db: Session = Depends(get_db)):
    q = db.query(AuditLog)
    if ticket_id is not None:
        q = q.filter_by(ticket_id=ticket_id)
    return [_audit_row(e) for e in q.order_by(AuditLog.id.desc()).limit(limit)]


app.include_router(api)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", dependencies=[Depends(current_user)])
def ui():
    return FileResponse(STATIC_DIR / "index.html")
