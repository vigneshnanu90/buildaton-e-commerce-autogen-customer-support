"""FAQ knowledge base: Markdown documents (source of truth) + a ChromaDB vector index (RAG).

Document format (data/faqs/*.md):

    # Shipping FAQ
    Category: Shipping

    ## How much does shipping cost?
    Answer text, one or more lines...

Answers the support agent gives to new questions are appended to data/faqs/learned_faq.md, where
each entry carries its own metadata lines:

    ## Do you offer gift wrapping?
    Id: learned-1a2b3c4d
    Category: Orders
    Learned: 2026-12-06T10:00:00Z
    Answer text...
"""

import logging
import re
import threading
from pathlib import Path

from app.config import get_settings
from app.errors import ConflictError, NotFoundError
from app.rag.embeddings import Embedder, get_embedder, keyword_tokens
from app.rag.vector_store import FaqVectorStore
from app.schemas.faqs import Faq, FaqCreate, FaqSaveResult, KnowledgeStats
from app.utils import now_iso, short_id

log = logging.getLogger(__name__)
_write_lock = threading.Lock()
LEARNED_HEADER = (
    "# Learned from chat\n"
    "Answers the support agent gave to questions that weren't in the FAQ documents yet.\n"
    "Added automatically. Review them; delete an entry here (or via DELETE /api/faqs/{id}) to forget it.\n"
)
_META = re.compile(r"^(Id|Category|Learned):\s*(.+)$", re.I)
_STOPWORDS = {
    "the", "and", "how", "what", "can", "you", "does", "for", "with", "your", "are", "this", "that", "when",
    "why", "will", "from", "have", "about", "into", "not", "but", "any", "all", "get", "there", "was", "its",
}


# ---- documents ------------------------------------------------------------------------------

def _parse(path: Path) -> list[Faq]:
    learned = path.name == get_settings().learned_faqs_path.name
    file_category: str | None = None
    faqs: list[Faq] = []
    entry: dict | None = None

    def flush() -> None:
        if not entry:
            return
        category = entry.get("category") or file_category
        if not category:
            return
        faqs.append(Faq(
            id=entry.get("id") or f"{path.stem}-{len(faqs) + 1}", category=category.strip().title(),
            question=entry["question"], answer=" ".join(entry["answer"]).strip(), source=path.name,
            origin="learned" if learned else "document", learned_at=entry.get("learned"),
        ))

    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.startswith("## "):
            flush()
            entry = {"question": stripped[3:].strip(), "answer": []}
        elif entry is None:
            if stripped.lower().startswith("category:"):
                file_category = stripped.split(":", 1)[1].strip()
        elif stripped:
            meta = _META.match(stripped)
            if meta and not entry["answer"]:  # metadata lines come before the answer text
                entry[meta.group(1).lower()] = meta.group(2).strip()
            else:
                entry["answer"].append(stripped)
    flush()
    return faqs


def load_faqs() -> list[Faq]:
    folder = get_settings().faqs_dir
    if not folder.exists():
        return []
    faqs = []
    for path in sorted(folder.glob("*.md")):
        try:
            faqs.extend(_parse(path))
        except Exception:  # one bad document must not take the help center down
            log.exception("Skipping unreadable FAQ document %s", path.name)
    return faqs


# ---- retrieval ------------------------------------------------------------------------------

_stores: dict[tuple[str, str], FaqVectorStore] = {}
_stores_lock = threading.Lock()


def _documents_signature() -> tuple:
    """Changes whenever an FAQ document is added, removed or edited (by the app or by hand)."""
    folder = get_settings().faqs_dir
    if not folder.exists():
        return ()
    return tuple((p.name, p.stat().st_mtime_ns, p.stat().st_size) for p in sorted(folder.glob("*.md")))


def _store() -> FaqVectorStore:
    """The one shared vector store for the current data folder and embedder. It re-syncs with the
    documents only when they changed, so every caller (REST routes, agents) sees new answers at once
    and a search doesn't re-read and re-check every document."""
    s, embedder = get_settings(), get_embedder()
    key = (str(s.vector_db_dir), embedder.name)
    with _stores_lock:
        store = _stores.get(key)
        if store is None:
            store = _stores[key] = FaqVectorStore(embedder)
        signature = _documents_signature()
        if store.synced_signature != signature:
            store.sync(load_faqs())
            store.synced_signature = signature
    return store


def reset_store_cache() -> None:
    """Forget the shared stores (tests use a new data folder each time)."""
    with _stores_lock:
        _stores.clear()


def _keyword_search(query: str, faqs: list[Faq]) -> list[Faq]:
    words = [w for w in re.split(r"\W+", query.lower()) if len(w) > 2 and w not in _STOPWORDS]
    scored = []
    for f in faqs:
        hay, q = f"{f.question} {f.answer} {f.category}".lower(), f.question.lower()
        score = sum((2 if w in q else 1) for w in words if w in hay)
        if score:
            scored.append((score, f))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [f for _, f in scored]


def semantic_search(query: str, k: int = 5, category: str | None = None, kind: str | None = None,
                    mode: str | None = None) -> tuple[list[Faq], Embedder]:
    """Knowledge-base search (hybrid or dense, see RAG_RETRIEVAL). Returns (matches with similarity
    scores, embedder) so callers can apply its thresholds. kind="q" compares with FAQ questions only."""
    store = _store()
    return store.search(query, k=k, category=category, kind=kind, mode=mode), store.embedder


def keyword_match(query: str, faq: Faq) -> bool:
    """Every keyword of the query (stop words removed) appears in the FAQ. Short exact-term queries
    ("American Express", "PCI compliant") can score below the similarity threshold although the FAQ
    is exactly about them; this lets hybrid retrieval keep them."""
    words = set(keyword_tokens(query))
    return bool(words) and words <= set(keyword_tokens(f"{faq.question} {faq.category} {faq.answer}"))


def verdict(query: str, matches: list[Faq], embedder, hybrid: bool | None = None) -> tuple[str, list[Faq]]:
    """("strong" | "weak" | "none", the matches worth showing). strong = the top FAQ's similarity says it
    answers the question; weak = related (by similarity, or, in hybrid mode, by an exact keyword match)."""
    hybrid = get_settings().rag_retrieval != "dense" if hybrid is None else hybrid

    def related(f: Faq) -> bool:
        return (f.score or 0) >= embedder.weak_match or (hybrid and keyword_match(query, f))

    if not matches:
        return "none", []
    top = matches[0]
    label = "strong" if (top.score or 0) >= embedder.strong_match else "weak" if related(top) else "none"
    return label, [f for f in matches if related(f)]


def search_faqs(query: str = "", category: str | None = None, limit: int | None = None) -> list[Faq]:
    """Help-center search: everything when the query is empty, otherwise the related RAG results
    (see verdict), best first. Falls back to keyword search if the vector store fails."""
    if not query.strip():
        faqs = load_faqs()
        if category:
            faqs = [f for f in faqs if f.category.lower() == category.lower()]
        return faqs[:limit] if limit else faqs
    try:
        matches, embedder = semantic_search(query, k=limit or 10, category=category)
        return verdict(query, matches, embedder)[1]
    except Exception:
        log.exception("Vector search failed; using keyword search")
        faqs = [f for f in load_faqs() if not category or f.category.lower() == category.lower()]
        hits = _keyword_search(query, faqs)
        return hits[:limit] if limit else hits


# ---- learning -------------------------------------------------------------------------------

def add_learned_faq(data: FaqCreate) -> FaqSaveResult:
    """Add a new question/answer to the knowledge base, unless an equivalent question exists."""
    matches, embedder = semantic_search(data.question, k=1, kind="q")  # question vs question
    if matches and (matches[0].score or 0) >= embedder.duplicate:
        return FaqSaveResult(created=False, faq=matches[0], similar_score=matches[0].score)

    path = get_settings().learned_faqs_path
    faq_id, learned_at = short_id("learned-"), now_iso()
    question = " ".join(data.question.split())
    answer = " ".join(data.answer.split())
    with _write_lock:
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_text(LEARNED_HEADER, encoding="utf-8")
        with path.open("a", encoding="utf-8") as fh:
            fh.write(f"\n## {question}\nId: {faq_id}\nCategory: {data.category}\nLearned: {learned_at}\n{answer}\n")
    _store()  # embeds just the new entry
    faq = next(f for f in load_faqs() if f.id == faq_id)
    return FaqSaveResult(created=True, faq=faq, similar_score=matches[0].score if matches else None)


def delete_learned_faq(faq_id: str) -> Faq:
    faq = next((f for f in load_faqs() if f.id == faq_id), None)
    if not faq:
        raise NotFoundError(f"FAQ {faq_id} not found")
    if faq.origin != "learned":
        raise ConflictError("Only answers learned from chat can be deleted here; edit the FAQ document instead")
    path = get_settings().learned_faqs_path
    with _write_lock:
        text = path.read_text(encoding="utf-8")
        blocks = re.split(r"(?m)^(?=## )", text)
        path.write_text("".join(b for b in blocks if f"Id: {faq_id}\n" not in b), encoding="utf-8")
    _store()  # removes it from the index
    return faq


def stats() -> KnowledgeStats:
    faqs = load_faqs()
    store = _store()
    learned = sum(f.origin == "learned" for f in faqs)
    return KnowledgeStats(total=len(faqs), documents=len(faqs) - learned, learned=learned,
                          indexed=store.count(), embedder=store.embedder.name)
