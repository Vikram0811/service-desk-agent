"""Build the policy index (calls OpenAI embeddings once):  python -m scripts.index_policies"""
from app.db import SessionLocal, init_db
from app.knowledge import index_policies
from app.llm import make_embedder


def main() -> None:
    init_db()
    with SessionLocal() as db:
        n = index_policies(db, make_embedder())
        print(f"indexed {n} policies")


if __name__ == "__main__":
    main()
