"""
Embedders turn text into vectors (lists of numbers) so we can search by meaning.

Two implementations behind the same two methods (embed_documents, embed_query):
  OpenAIEmbedder   - the real one (text-embedding-3-small). Needs an API key.
  HashingEmbedder  - a tiny offline stand-in used in tests. It only matches shared
                     words, so it is NOT semantic, but it is deterministic and free.
"""
import hashlib
import math
import re


def normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(x * x for x in vec)) or 1.0
    return [x / norm for x in vec]


def cosine(a: list[float], b: list[float]) -> float:
    """Both vectors are unit length, so cosine similarity is just the dot product."""
    return sum(x * y for x, y in zip(a, b))


class OpenAIEmbedder:
    def __init__(self, model: str = "text-embedding-3-small"):
        from langchain_openai import OpenAIEmbeddings

        self._emb = OpenAIEmbeddings(model=model)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [normalize(v) for v in self._emb.embed_documents(texts)]

    def embed_query(self, text: str) -> list[float]:
        return normalize(self._emb.embed_query(text))


_STOP = {"the", "a", "an", "to", "of", "and", "or", "is", "are", "for", "in", "on", "my",
         "i", "do", "how", "can", "what", "it", "be", "with", "that", "this", "by", "at"}


class HashingEmbedder:
    def __init__(self, dim: int = 512):
        self.dim = dim

    def _vec(self, text: str) -> list[float]:
        v = [0.0] * self.dim
        for w in re.findall(r"[a-z0-9]+", text.lower()):
            if w in _STOP:
                continue
            h = int(hashlib.md5(w.encode()).hexdigest(), 16)
            v[h % self.dim] += 1.0
        return normalize(v)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)
