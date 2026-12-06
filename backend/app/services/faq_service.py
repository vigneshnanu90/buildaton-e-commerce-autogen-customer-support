"""FAQ documents (data/faqs/*.md).

Document format:

    # Orders FAQ
    Category: Orders

    ## Where is my order?
    Answer text, one or more lines...

    ## Next question?
    ...
"""

import re
from pathlib import Path

from app.config import get_settings
from app.schemas.faqs import Faq

_STOPWORDS = {
    "the", "and", "how", "what", "can", "you", "does", "for", "with", "your", "are", "this", "that", "when",
    "why", "will", "from", "have", "about", "into", "not", "but", "any", "all", "get", "there", "was", "its",
}


def _parse(path: Path) -> list[Faq]:
    category, faqs = None, []
    question, answer = None, []

    def flush() -> None:
        if question and category:
            faqs.append(Faq(id=f"{path.stem}-{len(faqs) + 1}", category=category, question=question,
                            answer=" ".join(answer).strip(), source=path.name))

    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped.lower().startswith("category:"):
            category = stripped.split(":", 1)[1].strip()
        elif stripped.startswith("## "):
            flush()
            question, answer = stripped[3:].strip(), []
        elif question and stripped:
            answer.append(stripped)
    flush()
    return faqs


def load_faqs() -> list[Faq]:
    folder = get_settings().faqs_dir
    if not folder.exists():
        return []
    return [faq for path in sorted(folder.glob("*.md")) for faq in _parse(path)]


def search_faqs(query: str = "", category: str | None = None, limit: int | None = None) -> list[Faq]:
    """Keyword search over the FAQ documents, best match first. Empty query returns everything."""
    faqs = load_faqs()
    if category:
        faqs = [f for f in faqs if f.category.lower() == category.lower()]
    words = [w for w in re.split(r"\W+", query.lower()) if len(w) > 2 and w not in _STOPWORDS]
    if words:
        scored = []
        for f in faqs:
            haystack = f"{f.question} {f.answer} {f.category}".lower()
            question = f.question.lower()
            # a hit in the question counts double
            score = sum((2 if w in question else 1) for w in words if w in haystack)
            if score:
                scored.append((score, f))
        scored.sort(key=lambda x: x[0], reverse=True)
        faqs = [f for _, f in scored]
    return faqs[:limit] if limit else faqs
