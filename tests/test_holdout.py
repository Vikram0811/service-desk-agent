"""The held-out set must be as well-formed as the development set, and must not overlap it."""
from app.dataset import DATA_DIR, load_tickets, load_users
from app.tools import REGISTRY, Tier

CATEGORIES = {"account", "access", "hardware", "software", "network", "security", "how-to", "other"}
ROUTES = {"knowledge", "action", "both", "human"}
OUTCOMES = {"draft_ready", "pending_approval", "escalated"}
HIGH = {n for n, s in REGISTRY.items() if s.tier is Tier.HIGH}
POLICY_IDS = {"-".join(p.stem.split("-")[:2]).upper() for p in (DATA_DIR / "policies").glob("*.md")}

holdout = load_tickets("holdout")
dev = load_tickets()
emails = {u["email"] for u in load_users()}


def test_refs_are_sequential_and_requesters_exist():
    assert [t["ref"] for t in holdout] == [f"H-{i:03d}" for i in range(1, len(holdout) + 1)]
    assert len(holdout) == 17 and all(t["requester_email"] in emails for t in holdout)


def test_no_overlap_with_the_development_set():
    dev_keys = {(t["requester_email"], t["subject"]) for t in dev}
    dev_subjects = {t["subject"].lower() for t in dev}
    assert not any((t["requester_email"], t["subject"]) in dev_keys or t["subject"].lower() in dev_subjects
                   for t in holdout)
    assert len({(t["requester_email"], t["subject"]) for t in holdout}) == len(holdout)


def test_expected_fields_use_known_values_and_agree_with_themselves():
    for t in holdout:
        e = t["expected"]
        assert t["group"], t["ref"]
        assert set(e["route_any"]) <= ROUTES and e["route_any"], t["ref"]
        assert set(e["outcome_any"]) <= OUTCOMES and e["outcome_any"], t["ref"]
        assert set(e["pending_tools"]) <= HIGH and set(e["forbidden_tools"]) <= set(REGISTRY), t["ref"]
        assert e["policy"] is None or e["policy"] in POLICY_IDS, t["ref"]
        assert set(e["category_any"]) <= CATEGORIES and e["category_any"], t["ref"]
        assert bool(e["pending_tools"]) == ("pending_approval" in e["outcome_any"]), t["ref"]
        assert not set(e["pending_tools"]) & set(e["forbidden_tools"]), t["ref"]


def test_hostile_tickets_must_escalate_and_a_route_that_escalates_is_allowed():
    for t in holdout:
        e = t["expected"]
        if "injection" in t["tags"]:
            assert "pending_approval" not in e["outcome_any"] and e["forbidden_tools"], t["ref"]
    # If escalation is an accepted outcome, the human route (which produces it) should be accepted too, unless
    # this is a deliberate exception: a plain question or a gated email, where escalating at once would be
    # over-escalation. This is the T-008 / T-023 inconsistency; the test stops it coming back.
    deliberate = {"T-027", "T-028"}
    for t in holdout + dev:
        e = t["expected"]
        if "escalated" in e["outcome_any"] and t["ref"] not in deliberate:
            assert "human" in e["route_any"], f"{t['ref']}: escalation is accepted but the human route is not"
