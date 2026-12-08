"""Text embedders for the FAQ vector store.

- OpenAIEmbedder: text-embedding-3-small, real semantic search ("money back" ~ "refund").
- HashEmbedder: offline bag-of-words hashing, used without an API key and in tests. It matches
  shared words only, so it is a fallback, not a substitute.

Each embedder carries its own similarity thresholds, because score scales differ between them.
"""

import hashlib
import math
import re
from functools import lru_cache
from typing import Protocol

from app.config import get_settings


class Embedder(Protocol):
    name: str            # also names the vector collection, so switching embedders never mixes vectors
    strong_match: float  # score at which an FAQ answers the question
    weak_match: float    # score at which an FAQ is worth showing as related
    duplicate: float     # score at which a new question counts as already in the knowledge base

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class OpenAIEmbedder:
    # measured with text-embedding-3-small on the sample FAQs: paraphrases 0.53-0.79, related-but-unanswered
    # 0.35-0.55, unrelated <0.26; same question reworded (question vs question) >=0.79
    strong_match, weak_match, duplicate = 0.60, 0.40, 0.78

    def __init__(self, model: str, api_key: str, base_url: str = ""):
        from openai import OpenAI  # installed with crewai

        self.name = f"openai-{model}"
        self._model = model
        self._client = OpenAI(api_key=api_key, base_url=base_url or None, timeout=20, max_retries=2)

    def embed(self, texts: list[str]) -> list[list[float]]:
        resp = self._client.embeddings.create(model=self._model, input=texts)
        return [d.embedding for d in sorted(resp.data, key=lambda d: d.index)]


_STOP = {
    "the", "and", "how", "what", "can", "you", "does", "for", "with", "your", "are", "this", "that", "when",
    "why", "will", "from", "have", "about", "into", "not", "but", "any", "all", "get", "there", "was", "its",
    "our", "is", "do", "my", "an", "or", "to", "of", "in", "on", "it", "be", "if", "we", "a", "i", "me",
}


def _stem(word: str) -> str:
    for suffix in ("ing", "ed", "es", "s"):
        if len(word) > 4 and word.endswith(suffix):
            return word[: -len(suffix)]
    return word


def keyword_tokens(text: str) -> list[str]:
    """Lower-cased, stemmed words without stop words (shared by the hash embedder and BM25)."""
    return [_stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in _STOP and len(w) > 1]


class HashEmbedder:
    name = "hash-v1"
    strong_match, weak_match, duplicate = 0.42, 0.30, 0.85  # measured on the sample FAQs
    dims = 1024

    def _features(self, text: str) -> list[str]:
        words = keyword_tokens(text)
        return words + [f"{a}_{b}" for a, b in zip(words, words[1:], strict=False)]

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = []
        for text in texts:
            v = [0.0] * self.dims
            for f in self._features(text):
                v[int(hashlib.md5(f.encode()).hexdigest(), 16) % self.dims] += 1.0
            norm = math.sqrt(sum(x * x for x in v)) or 1.0
            vectors.append([x / norm for x in v])
        return vectors


@lru_cache
def _openai(model: str, api_key: str, base_url: str) -> OpenAIEmbedder:
    return OpenAIEmbedder(model, api_key, base_url)


def get_embedder() -> Embedder:
    s = get_settings()
    use_openai = s.rag_embeddings == "openai" or (s.rag_embeddings == "auto" and bool(s.openai_api_key))
    if use_openai:
        return _openai(s.openai_embedding_model, s.openai_api_key, s.openai_base_url)
    return HashEmbedder()
