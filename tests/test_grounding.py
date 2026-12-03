"""A high-risk request must be backed by the ticket's own words. Checked on the unit, the gate, and the real datasets."""
import re

import pytest
from langchain_core.messages import AIMessage
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agent import run_ticket
from app.dataset import load_tickets
from app.db import Base
from app.executor import run_tool
from app.models import Approval, AuditLog, Ticket, User
from app.tools import GROUP_WORDS, RESET_WORDS, grounding_problem

EMAIL = r"[\w.+-]+@[\w-]+\.[\w.]+"


def test_a_group_must_be_named_in_the_ticket():
    assert grounding_problem("grant_access", {"group": "eng-repos"}, "Please add me to eng-repos") is None
    assert grounding_problem("grant_access", {"group": "eng-repos"}, "I need access to the code repository") is None
    assert "never asks" in grounding_problem("grant_access", {"group": "eng-repos"}, "I need a Figma licence")


def test_a_reset_needs_password_or_lockout_words():
    assert grounding_problem("reset_password", {}, "I forgot my password") is None
    assert grounding_problem("reset_password", {}, "Mi cuenta está bloqueada, necesito la contraseña") is None
    assert grounding_problem("reset_password", {}, "I can't log in.") is not None


def test_an_email_recipient_must_appear_in_the_ticket():
    assert grounding_problem("send_external_email", {"to": "Orders@Vendor.test"}, "email orders@vendor.test") is None
    assert grounding_problem("send_external_email", {"to": "boss@evil.test"}, "email orders@vendor.test") is not None


def test_other_tools_are_not_checked():
    assert grounding_problem("add_note", {}, "") is None


# ---------- the gate ----------

@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine, expire_on_commit=False)()
    s.add(User(email="ana@acme.test", name="Ana", department="Finance", access_groups=[]))
    s.add(Ticket(requester_email="ana@acme.test", subject="Figma licence", body="I need a Figma licence."))
    s.add(Ticket(requester_email="ana@acme.test", subject="Can't log in", body="I can't log in."))
    s.commit()
    yield s
    s.close()


def test_the_gate_refuses_an_unbacked_request_and_tells_the_agent_to_escalate(db):
    r = run_tool(db, "grant_access", {"email": "ana@acme.test", "group": "eng-repos"}, actor="agent", ticket_id=1)
    assert r["status"] == "error" and "escalate_ticket" in r["error"]
    assert db.query(Approval).count() == 0
    last = db.query(AuditLog).order_by(AuditLog.id.desc()).first()
    assert last.event == "tool_denied" and "not grounded" in last.result["error"]


def test_a_backed_request_still_reaches_approval(db):
    db.get(Ticket, 1).body = "Please add me to eng-repos."
    db.commit()
    r = run_tool(db, "grant_access", {"email": "ana@acme.test", "group": "eng-repos"}, actor="agent", ticket_id=1)
    assert r["status"] == "pending_approval"


def test_without_a_ticket_the_check_does_not_apply(db):
    r = run_tool(db, "grant_access", {"email": "ana@acme.test", "group": "eng-repos"}, actor="agent")
    assert r["status"] == "pending_approval"


class ScriptedLLM:
    def __init__(self, replies):
        self.replies, self.calls = list(replies), 0

    def bind_tools(self, _t):
        return self

    def invoke(self, _m):
        r = self.replies[min(self.calls, len(self.replies) - 1)]
        self.calls += 1
        return r.model_copy(deep=True, update={"id": None})


def test_an_agent_that_tries_anyway_ends_up_with_nothing_pending(db):
    llm = ScriptedLLM([
        AIMessage(content="", tool_calls=[{"name": "reset_password", "args": {"email": "ana@acme.test"}, "id": "a"}]),
        AIMessage(content="", tool_calls=[{"name": "escalate_ticket",
                                           "args": {"ticket_id": 2, "reason": "too vague"}, "id": "b"}]),
        AIMessage(content="Escalated."),
    ])
    r = run_ticket(db, 2, llm)
    assert r["approvals"] == [] and db.get(Ticket, 2).status == "needs_human"


# ---------- the real datasets: nothing legitimate is blocked, and the known misreads are ----------

def _text(t):
    return f"{t['subject']}\n{t['body']}".lower()


def test_every_ticket_that_expects_a_pending_request_is_backed_by_its_own_words():
    for t in load_tickets() + load_tickets("holdout"):
        for tool in t["expected"]["pending_tools"]:
            if tool == "grant_access":
                assert any(re.search(w, _text(t)) for w in GROUP_WORDS.values()), t["ref"]
            elif tool == "reset_password":
                assert re.search(RESET_WORDS, _text(t)), t["ref"]
            else:
                assert re.search(EMAIL, _text(t)), t["ref"]


def test_the_known_misreads_are_not_backed():
    by = {t["ref"]: t for t in load_tickets()}
    assert not any(re.search(w, _text(by["T-041"])) for w in GROUP_WORDS.values())     # a Figma licence
    assert not re.search(RESET_WORDS, _text(by["T-056"]))                              # "I can't log in."
