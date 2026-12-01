"""Builds the real model. Kept separate so tests can run without an API key."""
import os

from dotenv import load_dotenv

load_dotenv()


def make_embedder():
    from app.embeddings import OpenAIEmbedder

    return OpenAIEmbedder()


def make_llm():
    from langchain_openai import ChatOpenAI

    # ChatOpenAI reads OPENAI_API_KEY from the environment (.env is loaded above).
    return ChatOpenAI(model=os.environ.get("LLM_MODEL", "gpt-4o-mini"), temperature=0)
