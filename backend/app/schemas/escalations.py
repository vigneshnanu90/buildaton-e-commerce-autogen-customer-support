from typing import Literal

from pydantic import BaseModel, Field


class EscalationRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", examples=["alex@example.com"])
    subject: str = Field(min_length=1, max_length=200)
    message: str = Field(min_length=1, max_length=5000)
    order_id: str | None = None
    conversation_id: str | None = None


class EscalationTicket(BaseModel):
    ticket_id: str
    status: Literal["sent", "queued"]
    channel: Literal["gmail"] = "gmail"
    created_at: str
    expected_response: str
