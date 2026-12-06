"""FAQ vector store on ChromaDB (persistent, in backend/data/vector_db).

The FAQ documents in data/faqs/*.md are the source of truth; the vector index is derived from them.
Before each search the index is synced with the documents: new or edited entries are embedded and
upserted, removed ones are deleted. Only changed entries are re-embedded (content hash per entry),
so a sync after one learned answer costs one embedding call.

Each FAQ is stored as two vectors: its question alone ("q") and question + answer ("qa"). Matching a
customer's question against FAQ questions is the strongest signal; the "qa" vector also finds FAQs whose
answer covers the topic. A search keeps the better of the two scores per FAQ.
"""

import hashlib
import logging
import threading
from pathlib import Path

import chromadb

from app.config import get_settings
from app.rag.embeddings import Embedder, get_embedder
from app.schemas.faqs import Faq

log = logging.getLogger(__name__)

_clients: dict[str, chromadb.ClientAPI] = {}
_lock = threading.RLock()


def _client(path: Path) -> chromadb.ClientAPI:
    key = str(path.resolve())
    if key not in _clients:
        path.mkdir(parents=True, exist_ok=True)
        _clients[key] = chromadb.PersistentClient(
            path=key, settings=chromadb.Settings(anonymized_telemetry=False, allow_reset=True))
    return _clients[key]


KINDS = ("q", "qa")


def _text(faq: Faq, kind: str) -> str:
    if kind == "q":
        return faq.question
    return f"Question: {faq.question}\nCategory: {faq.category}\nAnswer: {faq.answer}"


def _hash(faq: Faq) -> str:
    return hashlib.sha1(f"{faq.category}|{faq.question}|{faq.answer}|{faq.source}".encode()).hexdigest()


def _metadata(faq: Faq, kind: str) -> dict:
    # Chroma metadata values can't be None
    return {"faq_id": faq.id, "kind": kind, "category": faq.category, "question": faq.question, "answer": faq.answer, "source": faq.source,
            "origin": faq.origin, "learned_at": faq.learned_at or "", "hash": _hash(faq)}


def _from_metadata(faq_id: str, m: dict, score: float) -> Faq:
    return Faq(id=faq_id, category=m["category"], question=m["question"], answer=m["answer"], source=m["source"],
               origin=m.get("origin", "document"), learned_at=m.get("learned_at") or None, score=round(score, 3))


class FaqVectorStore:
    def __init__(self, embedder: Embedder | None = None):
        self.embedder = embedder or get_embedder()
        self._collection = _client(get_settings().vector_db_dir).get_or_create_collection(
            name=f"faqs-{self.embedder.name}",
            embedding_function=None,  # we pass our own vectors
            metadata={"hnsw:space": "cosine", "embedder": self.embedder.name},
        )

    def sync(self, faqs: list[Faq]) -> dict:
        """Make the index match the documents. Returns what changed."""
        with _lock:
            existing = self._collection.get(include=["metadatas"])
            have = {i: (m or {}).get("hash") for i, m in zip(existing["ids"], existing["metadatas"])}
            want = {f"{kind}:{f.id}": (f, kind) for f in faqs for kind in KINDS}
            stale = [i for i in have if i not in want]
            changed = [(vid, f, kind) for vid, (f, kind) in want.items() if have.get(vid) != _hash(f)]
            if stale:
                self._collection.delete(ids=stale)
            if changed:
                texts = [_text(f, kind) for _, f, kind in changed]
                self._collection.upsert(
                    ids=[vid for vid, _, _ in changed],
                    embeddings=self.embedder.embed(texts),
                    documents=texts,
                    metadatas=[_metadata(f, kind) for _, f, kind in changed],
                )
                log.info("FAQ index: embedded %d vectors, removed %d", len(changed), len(stale))
            return {"embedded": len(changed), "removed": len(stale), "total": self.count()}

    def search(self, query: str, k: int = 5, category: str | None = None, kind: str | None = None) -> list[Faq]:
        """Nearest FAQs by cosine similarity, best first; Faq.score = similarity (1 = identical).
        kind="q" compares with FAQ questions only (used to spot duplicates)."""
        filters = [f for f in ({"category": category} if category else None, {"kind": kind} if kind else None) if f]
        where = filters[0] if len(filters) == 1 else {"$and": filters} if filters else None
        with _lock:
            n = self._collection.count()
            if not n or not query.strip():
                return []
            res = self._collection.query(
                query_embeddings=self.embedder.embed([query]),
                n_results=min(k * len(KINDS), n),
                where=where,
                include=["metadatas", "distances"],
            )
        best: dict[str, Faq] = {}
        for m, d in zip(res["metadatas"][0], res["distances"][0]):
            faq = _from_metadata(m["faq_id"], m, 1.0 - d)
            if faq.id not in best or faq.score > best[faq.id].score:
                best[faq.id] = faq
        return sorted(best.values(), key=lambda f: f.score, reverse=True)[:k]

    def count(self) -> int:
        """Number of FAQs in the index (each has one vector per kind)."""
        return self._collection.count() // len(KINDS)


def reset_clients() -> None:
    """Forget cached clients (tests use a new data folder each time)."""
    with _lock:
        _clients.clear()
