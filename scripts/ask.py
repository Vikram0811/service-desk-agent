"""
Ask the knowledge worker a question and SEE the retrieval scores:
    python -m scripts.ask "how do I request a new laptop"
Use the scores to tune MIN_SCORE in app/knowledge.py.
"""
import argparse

from app.db import SessionLocal, init_db
from app.knowledge import MIN_SCORE, answer_question, search
from app.llm import make_embedder, make_llm


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    args = parser.parse_args()

    init_db()
    embedder = make_embedder()
    with SessionLocal() as db:
        print(f"\nTop matches (threshold {MIN_SCORE}):")
        for h in search(db, embedder, args.question):
            flag = "KEEP" if h["score"] >= MIN_SCORE else "drop"
            print(f"  {h['score']:.3f} {flag}  {h['doc_id']}  {h['title']}")
        r = answer_question(db, make_llm(), embedder, args.question)
        print(f"\nfound={r['found']}  sources={r['sources']}  ({r['reason']})")
        print(f"\n{r['answer'] or 'No matching policy: this would go to a human.'}\n")


if __name__ == "__main__":
    main()
