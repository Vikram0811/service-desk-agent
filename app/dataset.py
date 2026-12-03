"""Loads the synthetic users and labelled tickets. Shared by the seed script, tests and (Step 8) the eval."""
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def load_users() -> list[dict]:
    return json.loads((DATA_DIR / "users.json").read_text(encoding="utf-8"))


def load_tickets(name: str = "tickets") -> list[dict]:
    """`tickets` is the development set. `holdout` is the held-out set used to check the fixes generalise."""
    return json.loads((DATA_DIR / f"{name}.json").read_text(encoding="utf-8"))
