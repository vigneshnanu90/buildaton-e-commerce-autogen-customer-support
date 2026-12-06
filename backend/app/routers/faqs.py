from fastapi import APIRouter, Query

from app.schemas.faqs import Faq, FaqCategory
from app.services import faq_service

router = APIRouter(prefix="/api/faqs", tags=["FAQs (Support Agent · documents)"])


@router.get("", response_model=list[Faq], summary="Search the FAQ documents")
def search_faqs(q: str = Query("", description="Keywords; empty returns all"), category: FaqCategory | None = None):
    return faq_service.search_faqs(q, category)
