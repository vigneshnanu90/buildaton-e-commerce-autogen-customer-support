from fastapi import APIRouter, Query, status

from app.schemas.faqs import Faq, FaqCategory, FaqCreate, FaqSaveResult, KnowledgeStats
from app.services import faq_service

router = APIRouter(prefix="/api/faqs", tags=["FAQs (Support Agent · RAG)"])


@router.get("", response_model=list[Faq],
            summary="All FAQs, or a semantic (vector) search with a similarity score per match")
def search_faqs(q: str = Query("", description="Question or keywords; empty returns all"),
                category: FaqCategory | None = None):
    return faq_service.search_faqs(q, category)


@router.get("/stats", response_model=KnowledgeStats, summary="Knowledge base size and vector index status")
def stats():
    return faq_service.stats()


@router.post("", response_model=FaqSaveResult, status_code=status.HTTP_201_CREATED,
             summary="Add a question/answer to the knowledge base (skipped if an equivalent one exists)")
def add_faq(body: FaqCreate):
    return faq_service.add_learned_faq(body)


@router.delete("/{faq_id}", response_model=Faq, summary="Delete an answer that was learned from chat")
def delete_faq(faq_id: str):
    return faq_service.delete_learned_faq(faq_id)
