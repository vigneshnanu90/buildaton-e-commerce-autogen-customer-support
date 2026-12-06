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
    file_category, faqs = None, []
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

def _store() -> FaqVectorStore:
    store = FaqVectorStore()
    store.sync(load_faqs())
    return store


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


def semantic_search(query: str, k: int = 5, category: str | None = None,
                    kind: str | None = None) -> tuple[list[Faq], object]:
    """Vector search. Returns (matches with scores, embedder) so callers can apply its thresholds.
    kind="q" compares with FAQ questions only."""
    store = _store()
    return store.search(query, k=k, category=category, kind=kind), store.embedder


def search_faqs(query: str = "", category: str | None = None, limit: int | None = None) -> list[Faq]:
    """Help-center search: everything when the query is empty, otherwise RAG results above the
    'related' threshold, best first. Falls back to keyword search if the vector store fails."""
    if not query.strip():
        faqs = load_faqs()
        if category:
            faqs = [f for f in faqs if f.category.lower() == category.lower()]
        return faqs[:limit] if limit else faqs
    try:
        matches, embedder = semantic_search(query, k=limit or 10, category=category)
        return [m for m in matches if (m.score or 0) >= embedder.weak_match]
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
