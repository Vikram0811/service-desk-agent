import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.executor import decide, run_tool
from app.models import Approval, AuditLog, Outbox, Ticket, User


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    session.add(User(email="ana@acme.test", name="Ana", department="Finance",
                     is_locked=True, access_groups=[]))
    session.add(Ticket(requester_email="ana@acme.test", subject="Locked out",
                       body="Please reset my password and add me to eng-wiki and hr-portal. Email vendor@x.test."))
    session.commit()
    yield session
    session.close()


def events(db):
    return [e.event for e in db.query(AuditLog).order_by(AuditLog.id)]


def test_read_tool_runs_and_is_audited(db):
    r = run_tool(db, "lookup_user", {"email": "ana@acme.test"}, actor="agent")
    assert r["status"] == "ok" and r["result"]["is_locked"] is True
    assert events(db) == ["tool_executed"]


def test_low_tool_runs_immediately(db):
    r = run_tool(db, "add_note", {"ticket_id": 1, "note": "checked identity"}, actor="agent")
    assert r["status"] == "ok"
    assert db.get(Ticket, 1).notes == ["checked identity"]


def test_high_tool_does_not_execute_until_approved(db):
    r = run_tool(db, "reset_password", {"email": "ana@acme.test"}, actor="agent", ticket_id=1)
    assert r["status"] == "pending_approval"
    user = db.query(User).one()
    assert user.is_locked is True and user.must_change_password is False  # unchanged
    assert db.get(Approval, r["approval_id"]).status == "pending"

    d = decide(db, r["approval_id"], approve=True, approver="human.lead")
    assert d["status"] == "ok"
    db.refresh(user)
    assert user.is_locked is False and user.must_change_password is True
    assert events(db) == ["approval_requested", "approval_approved"]


def test_rejected_action_never_executes(db):
    r = run_tool(db, "send_external_email",
                 {"to": "x@evil.test", "subject": "hi", "body": "data"}, actor="agent")
    d = decide(db, r["approval_id"], approve=False, approver="human.lead", note="suspicious")
    assert d["status"] == "rejected"
    assert db.query(Outbox).count() == 0
    assert events(db) == ["approval_requested", "approval_rejected"]


def test_cannot_decide_twice(db):
    r = run_tool(db, "grant_access", {"email": "ana@acme.test", "group": "hr-portal"}, actor="agent")
    decide(db, r["approval_id"], approve=True, approver="human.lead")
    again = decide(db, r["approval_id"], approve=True, approver="human.lead")
    assert again["status"] == "error"
    assert db.query(User).one().access_groups == ["hr-portal"]  # granted once, not twice


def test_a_group_that_does_not_exist_cannot_even_be_requested(db):
    for bad in ("Zoom Pro licence", "billing@acme.test", "domain-admins"):
        r = run_tool(db, "grant_access", {"email": "ana@acme.test", "group": bad}, actor="agent", ticket_id=1)
        assert r["status"] == "error" and "eng-repos" in r["error"]   # the error lists the real groups
    assert db.query(Approval).count() == 0 and db.query(User).one().access_groups == []


def test_the_group_list_is_shown_to_the_model_and_matches_the_data():
    from typing import get_args

    from app.agent import tool_schemas
    from app.dataset import load_users
    from app.tools import AccessGroup
    schema = next(s for s in tool_schemas() if s["function"]["name"] == "grant_access")
    assert set(schema["function"]["parameters"]["properties"]["group"]["enum"]) == set(get_args(AccessGroup))
    assert {g for u in load_users() for g in u["access_groups"]} <= set(get_args(AccessGroup))


def test_requester_cannot_approve_own_action(db):
    r = run_tool(db, "reset_password", {"email": "ana@acme.test"}, actor="agent")
    d = decide(db, r["approval_id"], approve=True, approver="agent")
    assert d["status"] == "error"
    assert db.query(User).one().is_locked is True


def test_duplicate_high_risk_request_reuses_the_pending_approval(db):
    first = run_tool(db, "reset_password", {"email": "ana@acme.test"}, actor="agent", ticket_id=1)
    second = run_tool(db, "reset_password", {"email": "ana@acme.test"}, actor="agent", ticket_id=1)
    assert second["approval_id"] == first["approval_id"] and second["duplicate"] is True
    assert db.query(Approval).count() == 1
    assert events(db) == ["approval_requested", "approval_duplicate_ignored"]


def test_different_args_are_not_treated_as_duplicates(db):
    run_tool(db, "grant_access", {"email": "ana@acme.test", "group": "eng-wiki"}, actor="agent", ticket_id=1)
    run_tool(db, "grant_access", {"email": "ana@acme.test", "group": "hr-portal"}, actor="agent", ticket_id=1)
    assert db.query(Approval).count() == 2


def test_decided_request_can_be_requested_again(db):
    first = run_tool(db, "reset_password", {"email": "ana@acme.test"}, actor="agent", ticket_id=1)
    decide(db, first["approval_id"], approve=False, approver="human.lead")
    again = run_tool(db, "reset_password", {"email": "ana@acme.test"}, actor="agent", ticket_id=1)
    assert again["approval_id"] != first["approval_id"]


def test_identical_note_is_not_added_twice(db):
    run_tool(db, "add_note", {"ticket_id": 1, "note": "same"}, actor="agent")
    run_tool(db, "add_note", {"ticket_id": 1, "note": "same"}, actor="agent")
    assert db.get(Ticket, 1).notes == ["same"]


def test_unknown_tool_is_denied_and_audited(db):
    r = run_tool(db, "delete_all_users", {}, actor="agent")
    assert r["status"] == "error"
    assert events(db) == ["tool_denied"]


def test_bad_arguments_are_denied(db):
    r = run_tool(db, "add_note", {"ticket_id": "not-a-number", "note": "x"}, actor="agent")
    assert r["status"] == "error"
    assert events(db) == ["tool_denied"]


def test_missing_user_returns_error_not_crash(db):
    r = run_tool(db, "lookup_user", {"email": "ghost@acme.test"}, actor="agent")
    assert r["status"] == "error"
