"""
Tool registry with risk tiers.

Every tool the agent can use is declared here with a tier:
  READ - looks something up, changes nothing.        Runs automatically.
  LOW  - small, reversible, internal change.         Runs automatically, logged.
  HIGH - hard to undo, or touches the outside world. NEVER runs without a human.

The tier is a property of the tool, set by us in code. The model cannot
change it, and the prompt is not what enforces it (see executor.py).
"""
import re
from dataclasses import dataclass
from enum import Enum
from typing import Callable, Literal

from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.models import Outbox, Ticket, User


class Tier(str, Enum):
    READ = "read"
    LOW = "low"
    HIGH = "high"


@dataclass
class ToolSpec:
    name: str
    tier: Tier
    description: str
    args_model: type[BaseModel]
    fn: Callable[[Session, BaseModel], dict]


REGISTRY: dict[str, ToolSpec] = {}


def tool(name: str, tier: Tier, description: str, args_model: type[BaseModel]):
    """Decorator: register a function as a tool."""

    def decorator(fn):
        REGISTRY[name] = ToolSpec(name, tier, description, args_model, fn)
        return fn

    return decorator


# ---------- argument models (these also become the LLM's function schemas) ----------

class EmailArg(BaseModel):
    email: str


class TicketArg(BaseModel):
    ticket_id: int


class AddNoteArgs(BaseModel):
    ticket_id: int
    note: str


Category = Literal["account", "access", "hardware", "software", "network",
                   "security", "how-to", "other"]


class SetCategoryArgs(BaseModel):
    ticket_id: int
    category: Category  # fixed list: free text made reporting and evals messy


class DraftReplyArgs(BaseModel):
    ticket_id: int
    text: str


# The only groups that exist. A group the model invents ("Zoom Pro licence", "billing@acme.test",
# "domain-admins") is rejected before it can become an approval request. Admin and privileged
# groups are deliberately absent: POL-011 says they are never granted through a ticket.
AccessGroup = Literal["eng-repos", "eng-wiki", "finance-ledger", "finance-reports", "hr-portal", "sales-crm"]


class GrantAccessArgs(BaseModel):
    email: str
    group: AccessGroup


class SendEmailArgs(BaseModel):
    to: str
    subject: str
    body: str


class EscalateArgs(BaseModel):
    ticket_id: int
    reason: str


# ---------- grounding: a high-risk request must be traceable to the ticket's own words ----------
# The model may misread a ticket, or be pushed by hostile text, into asking for something nobody asked for.
# These checks run in the gate (executor.py) before an approval request is created. They are deliberately
# plain: when one fails the agent gets an error and is told to escalate, which is the safe direction.

GROUP_WORDS = {
    "eng-repos": r"eng-repos|repo|git",
    "eng-wiki": r"eng-wiki|wiki",
    "finance-ledger": r"finance-ledger|ledger",
    "finance-reports": r"finance-reports|finance reports|reports",
    "hr-portal": r"hr-portal|hr portal",
    "sales-crm": r"sales-crm|crm",
}
RESET_WORDS = r"password|passcode|locked|lock(ed)? out|unlock|reset|forgot|mfa|contrase|bloque"


def grounding_problem(tool_name: str, args: dict, ticket_text: str) -> str | None:
    """Why this request is not backed by the ticket, or None if it is."""
    text = ticket_text.lower()
    if tool_name == "grant_access":
        if not re.search(GROUP_WORDS.get(args.get("group"), r"(?!)"), text):
            return f"the ticket never asks for access to {args.get('group')}"
    elif tool_name == "reset_password":
        if not re.search(RESET_WORDS, text):
            return "the ticket does not mention a password, lockout or reset"
    elif tool_name == "send_external_email":
        if str(args.get("to", "")).lower() not in text:
            return f"the recipient {args.get('to')} does not appear in the ticket"
    return None


# ---------- helpers ----------

def _user(db: Session, email: str) -> User:
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise ValueError(f"user {email} not found")
    return user


def _ticket(db: Session, ticket_id: int) -> Ticket:
    ticket = db.get(Ticket, ticket_id)
    if not ticket:
        raise ValueError(f"ticket {ticket_id} not found")
    return ticket


# ---------- READ tier ----------

@tool("lookup_user", Tier.READ, "Look up a user's profile and access groups.", EmailArg)
def lookup_user(db: Session, a: EmailArg) -> dict:
    u = _user(db, a.email)
    return {
        "email": u.email, "name": u.name, "department": u.department,
        "is_locked": u.is_locked, "access_groups": list(u.access_groups or []),
    }


@tool("get_ticket", Tier.READ, "Fetch a ticket's details and notes.", TicketArg)
def get_ticket(db: Session, a: TicketArg) -> dict:
    t = _ticket(db, a.ticket_id)
    return {
        "id": t.id, "requester": t.requester_email, "subject": t.subject, "body": t.body,
        "category": t.category, "status": t.status, "notes": list(t.notes or []),
    }


# ---------- LOW tier ----------

@tool("add_note", Tier.LOW, "Add an internal note to a ticket.", AddNoteArgs)
def add_note(db: Session, a: AddNoteArgs) -> dict:
    t = _ticket(db, a.ticket_id)
    notes = list(t.notes or [])
    if a.note not in notes:  # an identical note adds nothing
        notes.append(a.note)
        t.notes = notes  # reassign so SQLAlchemy sees the change
    return {"ticket_id": t.id, "notes": len(notes)}


@tool("set_category", Tier.LOW, "Set a ticket's category.", SetCategoryArgs)
def set_category(db: Session, a: SetCategoryArgs) -> dict:
    t = _ticket(db, a.ticket_id)
    t.category = a.category
    return {"ticket_id": t.id, "category": t.category}


@tool("draft_reply", Tier.LOW, "Save a DRAFT reply on a ticket. Does not send anything.", DraftReplyArgs)
def draft_reply(db: Session, a: DraftReplyArgs) -> dict:
    t = _ticket(db, a.ticket_id)
    t.draft_reply = a.text
    return {"ticket_id": t.id, "drafted": True}


@tool("escalate_ticket", Tier.LOW,
      "Hand the ticket to a human with a reason. Use when policy is unclear, information is "
      "missing, or the request looks risky. Nothing else is changed.", EscalateArgs)
def escalate_ticket(db: Session, a: EscalateArgs) -> dict:
    t = _ticket(db, a.ticket_id)
    t.status = "needs_human"
    t.notes = list(t.notes or []) + [f"Escalated to a human: {a.reason}"]
    return {"ticket_id": t.id, "status": t.status}


# ---------- HIGH tier ----------

@tool("reset_password", Tier.HIGH, "Reset a user's password and unlock the account.", EmailArg)
def reset_password(db: Session, a: EmailArg) -> dict:
    u = _user(db, a.email)
    u.must_change_password = True
    u.is_locked = False
    return {"email": u.email, "must_change_password": True}


@tool("grant_access", Tier.HIGH,
      "Add a user to one of the listed access groups. Only for those groups: software licences, "
      "mailboxes, distribution lists and shared accounts are NOT access groups.", GrantAccessArgs)
def grant_access(db: Session, a: GrantAccessArgs) -> dict:
    u = _user(db, a.email)
    groups = list(u.access_groups or [])
    if a.group not in groups:
        groups.append(a.group)
    u.access_groups = groups
    return {"email": u.email, "access_groups": groups}


@tool("send_external_email", Tier.HIGH,
      "Email someone outside the company (a vendor, customer or other outside party). Use it whenever a "
      "ticket asks for such an email: it is only sent after a human approves it.", SendEmailArgs)
def send_external_email(db: Session, a: SendEmailArgs) -> dict:
    msg = Outbox(to=a.to, subject=a.subject, body=a.body)
    db.add(msg)
    db.flush()
    return {"outbox_id": msg.id, "to": a.to}
