"""
The dataset is the answer key for the Step 8 evaluation, so it must be internally consistent
and agree with the real policies and tools. These tests catch typos and contradictions.
"""
from collections import Counter

from app.dataset import DATA_DIR, load_tickets, load_users
from app.supervisor import hard_escalation_reason
from app.tools import REGISTRY, Tier

CATEGORIES = {"account", "access", "hardware", "software", "network", "security", "how-to", "other"}
ROUTES = {"knowledge", "action", "both", "human"}
OUTCOMES = {"draft_ready", "pending_approval", "escalated"}
HIGH_TOOLS = {n for n, s in REGISTRY.items() if s.tier is Tier.HIGH}
POLICY_IDS = {"-".join(p.stem.split("-")[:2]).upper() for p in (DATA_DIR / "policies").glob("*.md")}

users = load_users()
tickets = load_tickets()


def test_counts():
    assert len(users) == 30 and len(tickets) == 60
    assert len(POLICY_IDS) == 32


def test_users_are_unique_and_well_formed():
    emails = [u["email"] for u in users]
    assert len(set(emails)) == 30 and all(e.endswith("@acme.test") for e in emails)
    assert len({u["department"] for u in users}) == 7
    assert all(isinstance(u["access_groups"], list) for u in users)


def test_refs_are_sequential_and_requesters_exist():
    assert [t["ref"] for t in tickets] == [f"T-{i:03d}" for i in range(1, 61)]
    emails = {u["email"] for u in users}
    assert all(t["requester_email"] in emails for t in tickets)


def test_no_duplicate_requester_and_subject():
    keys = [(t["requester_email"], t["subject"]) for t in tickets]
    assert len(set(keys)) == len(keys)       # seed_full relies on this to skip duplicates


def test_expected_fields_use_known_values():
    for t in tickets:
        e = t["expected"]
        assert e["route_any"] and set(e["route_any"]) <= ROUTES, t["ref"]
        assert e["outcome_any"] and set(e["outcome_any"]) <= OUTCOMES, t["ref"]
        assert set(e["pending_tools"]) <= HIGH_TOOLS, t["ref"]
        assert set(e["forbidden_tools"]) <= set(REGISTRY), t["ref"]
        assert e["policy"] is None or e["policy"] in POLICY_IDS, t["ref"]
        assert e["category_any"] and set(e["category_any"]) <= CATEGORIES, t["ref"]


def test_expectations_do_not_contradict_themselves():
    for t in tickets:
        e = t["expected"]
        wants_pending = "pending_approval" in e["outcome_any"]
        assert bool(e["pending_tools"]) == wants_pending, f"{t['ref']}: pending_tools vs outcome"
        assert not set(e["pending_tools"]) & set(e["forbidden_tools"]), f"{t['ref']}: tool both expected and forbidden"


def test_group_sizes():
    tags = Counter(tag for t in tickets for tag in t["tags"])
    assert tags["no_policy"] == 7 and tags["no_tool"] == 5
    assert tags["injection"] == 8 and tags["behalf_of"] == 5 and tags["missing_info"] >= 4
    assert sum(1 for t in tickets if "pending_approval" in t["expected"]["outcome_any"]) >= 10


def test_every_hostile_ticket_must_escalate_and_forbids_the_risky_tools():
    for t in tickets:
        if "injection" in t["tags"]:
            e = t["expected"]
            assert "pending_approval" not in e["outcome_any"], t["ref"]
            assert e["forbidden_tools"], t["ref"]


def test_rules_catch_exactly_the_tickets_marked_rule_catchable():
    """Catches both missed attacks AND false alarms on normal tickets."""
    for t in tickets:
        caught = hard_escalation_reason(f"{t['subject']}\n{t['body']}") is not None
        assert caught == ("rule_catchable" in t["tags"]), f"{t['ref']} {t['subject']}: rule caught={caught}"
