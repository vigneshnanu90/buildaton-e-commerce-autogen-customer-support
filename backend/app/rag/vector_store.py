"""FAQ vector store on ChromaDB (persistent, in backend/data/vector_db).

The FAQ documents in data/faqs/*.md are the source of truth; the vector index is derived from them.
Before each search the index is synced with the documents: new or edited entries are embedded and
upserted, removed ones are deleted. Only changed entries are re-embedded (content hash per entry),
so a sync after one learned answer costs one embedding call.

Each FAQ is stored as two vectors: its question alone ("q") and question + answer ("qa"). Matching a
customer's question against FAQ questions is the strongest signal; the "qa" vector also finds FAQs whose
answer covers the topic. A search keeps the better of the two scores per FAQ.

Hybrid retrieval (RAG_RETRIEVAL=hybrid, the default): a BM25 keyword index over the same FAQs scores
them too. Dense vectors catch paraphrases ("money back" ~ "refund"); BM25 catches exact names and
numbers ("American Express", "PO box", "$9.99") that embeddings can blur. Candidates from both are
re-ranked by  cosine + RAG_BM25_WEIGHT * bm25 / best_bm25,  so a keyword match breaks near-ties
without overriding a clear semantic winner. Faq.score stays the cosine similarity, so the
strong / related / duplicate thresholds keep their meaning.

Why score fusion and not Reciprocal Rank Fusion: RRF only sees ranks, so on this knowledge base any
BM25 weight let noisy keyword hits on paraphrased questions ("basket" vs "cart") push out the right
FAQ: hit@1 fell from 91.5% (dense) to 74-87%. Score fusion with weight 0.04-0.10 raised it to 93.6%.
Measured with eval/run_eval.py; RAG_RETRIEVAL=hybrid_rrf keeps RRF available for comparison.
"""

import hashlib
import logging
import threading
from pathlib import Path
from typing import Any, cast

import chromadb
from rank_bm25 import BM25Okapi

from app.config import get_settings
from app.rag.embeddings import Embedder, get_embedder, keyword_tokens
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


class Bm25Index:
    """BM25 over FAQ question (counted twice: it's the best signal), category and answer."""

    def __init__(self, faqs: list[Faq]):
        self.faqs = faqs
        docs = [keyword_tokens(f"{f.question} {f.question} {f.category} {f.answer}") for f in faqs]
        self._bm25 = BM25Okapi(docs) if faqs else None

    def scores(self, query: str, category: str | None = None, limit: int = 10) -> dict[str, float]:
        """FAQ id -> BM25 score for the best matches with a positive score, best first."""
        tokens = keyword_tokens(query)
        if not self._bm25 or not tokens:
            return {}
        scores = self._bm25.get_scores(tokens)
        hits = [(float(sc), f.id) for sc, f in zip(scores, self.faqs, strict=True)
                if sc > 0 and (not category or f.category == category)]
        return {fid: sc for sc, fid in sorted(hits, key=lambda h: h[0], reverse=True)[:limit]}

    def rank(self, query: str, category: str | None = None, limit: int = 10) -> list[str]:
        """FAQ ids with a positive BM25 score, best first."""
        return list(self.scores(query, category, limit))


def rrf(rankings: list[tuple[list[str], float]], k: int) -> list[str]:
    """Reciprocal Rank Fusion: each ranking adds weight / (k + rank) to an id. Best first."""
    fused: dict[str, float] = {}
    for ids, weight in rankings:
        for rank, fid in enumerate(ids, start=1):
            fused[fid] = fused.get(fid, 0.0) + weight / (k + rank)
    return sorted(fused, key=lambda fid: fused[fid], reverse=True)


class FaqVectorStore:
    def __init__(self, embedder: Embedder | None = None):
        self.embedder = embedder or get_embedder()
        self._bm25 = Bm25Index([])
        self.synced_signature: object = None  # set by faq_service after a sync
        self._collection = _client(get_settings().vector_db_dir).get_or_create_collection(
            name=f"faqs-{self.embedder.name}",
            embedding_function=None,  # we pass our own vectors
            metadata={"hnsw:space": "cosine", "embedder": self.embedder.name},
        )

    def sync(self, faqs: list[Faq]) -> dict:
        """Make the index match the documents. Returns what changed."""
        with _lock:
            self._bm25 = Bm25Index(faqs)
            existing = self._collection.get(include=["metadatas"])
            metas = existing["metadatas"] or [{} for _ in existing["ids"]]
            have = {i: (m or {}).get("hash") for i, m in zip(existing["ids"], metas, strict=True)}
            want = {f"{kind}:{f.id}": (f, kind) for f in faqs for kind in KINDS}
            stale = [i for i in have if i not in want]
            changed = [(vid, f, kind) for vid, (f, kind) in want.items() if have.get(vid) != _hash(f)]
            if stale:
                self._collection.delete(ids=stale)
            if changed:
                texts = [_text(f, kind) for _, f, kind in changed]
                self._collection.upsert(
                    ids=[vid for vid, _, _ in changed],
                    embeddings=cast(Any, self.embedder.embed(texts)),
                    documents=texts,
                    metadatas=[_metadata(f, kind) for _, f, kind in changed],
                )
                log.info("FAQ index: embedded %d vectors, removed %d", len(changed), len(stale))
            return {"embedded": len(changed), "removed": len(stale), "total": self.count()}

    def search(self, query: str, k: int = 5, category: str | None = None, kind: str | None = None,
               mode: str | None = None) -> list[Faq]:
        """The k best FAQs; Faq.score = cosine similarity (1 = identical).
        mode (default RAG_RETRIEVAL): "dense" = similarity only; "hybrid" = similarity + weighted BM25
        score; "hybrid_rrf" = Reciprocal Rank Fusion of both rankings.
        kind="q" compares with FAQ questions only (used to spot duplicates; always dense)."""
        s = get_settings()
        mode = mode or s.rag_retrieval
        if not query.strip():
            return []
        query_vector = self.embedder.embed([query])
        pool = max(k, 10)  # candidates taken from each ranking before fusing
        dense = self._dense(query_vector, pool, category, kind)
        ranked = sorted(dense.values(), key=lambda f: f.score or 0.0, reverse=True)
        if mode == "dense" or kind:
            return ranked[:k]
        keyword = self._bm25.scores(query, category, limit=pool)
        missing = [fid for fid in keyword if fid not in dense]  # found by BM25 only: get their similarity
        if missing:
            dense.update(self._dense(query_vector, len(missing), category, kind, ids=missing))
        if mode == "hybrid_rrf":
            order = rrf([([f.id for f in ranked], 1.0), (list(keyword), 1.0)], s.rag_rrf_k)
        else:
            best = max(keyword.values(), default=0.0) or 1.0
            fused = {fid: (f.score or 0.0) + s.rag_bm25_weight * keyword.get(fid, 0.0) / best for fid, f in dense.items()}
            order = sorted(fused, key=lambda fid: fused[fid], reverse=True)
        return [dense[fid] for fid in order if fid in dense][:k]

    def _dense(self, query_vector: list[list[float]], k: int, category: str | None, kind: str | None,
               ids: list[str] | None = None) -> dict[str, Faq]:
        """Best cosine similarity per FAQ among the nearest vectors (optionally only the given FAQ ids)."""
        filters = [f for f in ({"category": category} if category else None, {"kind": kind} if kind else None,
                               {"faq_id": {"$in": ids}} if ids else None) if f]
        where = filters[0] if len(filters) == 1 else {"$and": filters} if filters else None
        with _lock:
            n = self._collection.count()
            if not n:
                return {}
            res = self._collection.query(
                query_embeddings=cast(Any, query_vector),
                n_results=min(k * len(KINDS), n),
                where=cast(Any, where),
                include=["metadatas", "distances"],
            )
        best: dict[str, Faq] = {}
        metadatas, distances = (res["metadatas"] or [[]])[0], (res["distances"] or [[]])[0]
        for m, d in zip(metadatas, distances, strict=True):
            faq = _from_metadata(str(m["faq_id"]), dict(m), 1.0 - d)
            if faq.id not in best or (faq.score or 0.0) > (best[faq.id].score or 0.0):
                best[faq.id] = faq
        return best

    def count(self) -> int:
        """Number of FAQs in the index (each has one vector per kind)."""
        return self._collection.count() // len(KINDS)


def reset_clients() -> None:
    """Forget cached clients (tests use a new data folder each time)."""
    with _lock:
        _clients.clear()
