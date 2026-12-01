"""
Knowledge-worker tests. The offline HashingEmbedder and a fixed fake LLM mean no API key.
These test OUR logic (threshold, 'no policy' path, citations, gate usage), not the model's wording.
"""
import pytest
from langchain_core.messages import AIMessage
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.embeddings import HashingEmbedder
from app.executor import run_tool
from app.knowledge import answer_question, answer_ticket, index_policies, search
from app.models import AuditLog, PolicyChunk, Ticket

MIN = 0.30  # threshold for the offline embedder (the real one is tuned separately)


class FixedLLM:
    def __init__(self, text):
        self.text, self.calls = text, 0

    def invoke(self, _messages):
        self.calls += 1
        return AIMessage(content=self.text)


@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    Base.metadata.create_all(engine)
    s = sessionmaker(bind=engine, expire_on_commit=False)()
    index_policies(s, HashingEmbedder())
    s.add(Ticket(requester_email="mei@acme.test", subject="How do I request a new laptop?",
                 body="My laptop is 5 years old. What is the process?"))
    s.add(Ticket(requester_email="mei@acme.test", subject="Pizza",
                 body="Can you recommend a good pizza restaurant near the office"))
    s.commit()
    yield s
    s.close()


def test_all_policies_are_indexed_with_ids(db):
    assert db.query(PolicyChunk).count() == 32
    assert db.query(PolicyChunk).filter_by(doc_id="POL-013").one().title == "Laptop refresh"


def test_reindexing_does_not_duplicate(db):
    index_policies(db, HashingEmbedder())
    assert db.query(PolicyChunk).count() == 32


def test_search_finds_the_right_policy(db):
    top = search(db, HashingEmbedder(), "How do I request a new laptop? It is 5 years old.")[0]
    assert top["doc_id"] == "POL-013"
    top = search(db, HashingEmbedder(), "I need access to finance-reports for a budget review")[0]
    assert top["doc_id"] == "POL-008"


def test_irrelevant_question_never_reaches_the_llm(db):
    llm = FixedLLM("Paris [POL-001]")
    r = answer_question(db, llm, HashingEmbedder(), "What is the capital of France", min_score=MIN)
    assert r["found"] is False and r["sources"] == []
    assert llm.calls == 0          # blocked by the threshold, model never called


def test_relevant_question_returns_answer_with_sources(db):
    llm = FixedLLM("After 4 years you can request a new laptop with manager approval [POL-013].")
    r = answer_question(db, llm, HashingEmbedder(),
                        "How do I request a new laptop? It is 5 years old.", min_score=MIN)
    assert r["found"] is True and "POL-013" in r["sources"] and llm.calls == 1


def test_sources_are_only_the_policies_actually_cited(db):
    llm = FixedLLM("Request one with manager approval [POL-013].")
    r = answer_question(db, llm, HashingEmbedder(),
                        "How do I request a new laptop? It is 5 years old.", min_score=0.15)
    assert len(search(db, HashingEmbedder(), "How do I request a new laptop?")) > 1  # several retrieved
    assert r["sources"] == ["POL-013"]                                               # one cited


def test_uncited_answer_falls_back_to_retrieved_sources(db):
    llm = FixedLLM("Request one with manager approval.")
    r = answer_question(db, llm, HashingEmbedder(),
                        "How do I request a new laptop? It is 5 years old.", min_score=MIN)
    assert r["found"] and "POL-013" in r["sources"]


def test_model_saying_insufficient_means_not_found(db):
    llm = FixedLLM("INSUFFICIENT")
    r = answer_question(db, llm, HashingEmbedder(),
                        "How do I request a new laptop? It is 5 years old.", min_score=MIN)
    assert r["found"] is False and r["reason"] == "model said insufficient"


def test_answer_ticket_saves_draft_through_the_gate(db):
    llm = FixedLLM("Request a laptop with manager approval [POL-013].")
    r = answer_ticket(db, 1, llm, HashingEmbedder(), min_score=MIN)
    t = db.get(Ticket, 1)
    assert r["found"] and t.draft_reply.startswith("Request a laptop")
    rows = db.query(AuditLog).all()
    assert [x.event for x in rows] == ["tool_executed", "tool_executed"]
    assert {x.actor for x in rows} == {"agent:knowledge-worker"}
    assert "POL-013" in t.notes[0]


def test_answer_ticket_with_no_policy_flags_for_human_and_drafts_nothing(db):
    llm = FixedLLM("anything")
    r = answer_ticket(db, 2, llm, HashingEmbedder(), min_score=MIN)
    t = db.get(Ticket, 2)
    assert r["found"] is False and t.draft_reply is None
    assert "no matching policy" in t.notes[0]
    assert llm.calls == 0


def test_category_must_be_from_the_fixed_list(db):
    bad = run_tool(db, "set_category", {"ticket_id": 1, "category": "Account Issues"}, actor="agent")
    assert bad["status"] == "error"
    ok = run_tool(db, "set_category", {"ticket_id": 1, "category": "hardware"}, actor="agent")
    assert ok["status"] == "ok"
