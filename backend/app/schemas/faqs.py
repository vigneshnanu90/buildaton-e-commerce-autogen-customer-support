from typing import Literal

from pydantic import BaseModel, Field

FaqCategory = Literal["Orders", "Shipping", "Returns", "Payments", "Cart", "Account", "Products"]


class Faq(BaseModel):
    id: str
    category: FaqCategory
    question: str
    answer: str
    source: str  # which FAQ document the answer came from
    origin: Literal["document", "learned"] = "document"  # "learned" = added from a chat answer
    learned_at: str | None = None
    score: float | None = Field(None, description="Similarity to the search query (1 = identical); only in searches")


class FaqCreate(BaseModel):
    question: str = Field(min_length=5, max_length=300)
    answer: str = Field(min_length=5, max_length=2000)
    category: FaqCategory


class FaqSaveResult(BaseModel):
    created: bool  # False = an equivalent question already existed
    faq: Faq
    similar_score: float | None = None


class KnowledgeStats(BaseModel):
    total: int
    documents: int
    learned: int
    indexed: int
    embedder: str
    vector_store: str = "chromadb"
