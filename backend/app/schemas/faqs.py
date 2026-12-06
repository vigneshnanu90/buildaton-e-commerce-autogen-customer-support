from typing import Literal

from pydantic import BaseModel

FaqCategory = Literal["Orders", "Shipping", "Returns", "Payments", "Cart", "Account"]


class Faq(BaseModel):
    id: str
    category: FaqCategory
    question: str
    answer: str
    source: str  # which FAQ document the answer came from
