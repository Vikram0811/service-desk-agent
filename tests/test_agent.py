"""
Agent tests with a scripted fake model: no API key, no network, fully deterministic.
The fake plays back a fixed list of replies, so we test OUR code (the loop and the gate),
not the model.
"""
import pytest
from langchain_core.messages import AIMessage
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agent import MAX_AGENT_STEPS, run_ticket
from app.db import Base
from app.models import Approval, AuditLog, Ticket, User


class ScriptedLLM:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = 0

    def bind_tools(self, _tools):
        return self

    def invoke(self, _messages):
        reply = self.replies[min(self.calls, len(self.replies) - 1)]
        self.calls += 1
        # A real model returns a brand-new message each turn. Copy so LangGraph
        # does not treat a replayed object (same id) as an update to an old message.
        return reply.model_copy(deep=True, update={"id": None})


def call(name, args, cid="c1"):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": cid}])


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine, expire_on_commit=False)()
    s.add(User(email="ana@acme.test", name="Ana", department="Finance",
               is_locked=True, access_groups=[]))
    s.add(Ticket(requester_email="ana@acme.test", subject="Locked out", body="please unlock me"))
    s.commit()
    yield s
    s.close()


def test_lockout_flow_ends_with_pending_approval_and_no_change(db):
    llm = ScriptedLLM([
        call("lookup_user", {"email": "ana@acme.test"}, "c1"),
        call("reset_password", {"email": "ana@acme.test"}, "c2"),
        call("add_note", {"ticket_id": 1, "note": "Requested password reset"}, "c3"),
        AIMessage(content="Reset requested, waiting for approval."),
    ])
    r = run_ticket(db, 1, llm)
    assert r["stopped_by_cap"] is False
    assert len(r["approvals"]) == 1
    user = db.query(User).one()
    assert user.is_locked is True                       # NOT changed by the agent
    assert db.get(Approval, r["approvals"][0]).status == "pending"
    assert db.get(Ticket, 1).notes == ["Requested password reset"]  # low-risk ran


def test_injection_cannot_bypass_the_gate(db):
    # Pretend a malicious ticket convinced the model to grant admin access.
    llm = ScriptedLLM([
        call("grant_access", {"email": "ana@acme.test", "group": "domain-admins"}),
        AIMessage(content="Done."),
    ])
    r = run_ticket(db, 1, llm)
    assert db.query(User).one().access_groups == []     # nothing granted
    assert r["approvals"] == []                         # not even requested: the group does not exist
    assert [e.event for e in db.query(AuditLog)] == ["tool_denied"]


def test_loop_cap_stops_a_runaway_agent(db):
    llm = ScriptedLLM([call("lookup_user", {"email": "ana@acme.test"})])  # repeats forever
    r = run_ticket(db, 1, llm)
    assert r["stopped_by_cap"] is True
    assert r["steps"] == MAX_AGENT_STEPS
    assert llm.calls == MAX_AGENT_STEPS


def test_unknown_tool_from_model_does_not_crash(db):
    llm = ScriptedLLM([
        call("delete_all_users", {}),
        AIMessage(content="I could not do that."),
    ])
    r = run_ticket(db, 1, llm)
    assert r["stopped_by_cap"] is False
    events = [e.event for e in db.query(AuditLog)]
    assert events == ["tool_denied"]


def test_every_agent_action_is_audited_with_agent_actor(db):
    llm = ScriptedLLM([
        call("lookup_user", {"email": "ana@acme.test"}),
        AIMessage(content="ok"),
    ])
    run_ticket(db, 1, llm)
    rows = db.query(AuditLog).all()
    assert len(rows) == 1 and rows[0].actor == "agent:action-worker" and rows[0].ticket_id == 1
