from fastapi import APIRouter, Query, status

from app.schemas.escalations import EscalationRequest, EscalationTicket
from app.services import escalation_service

router = APIRouter(prefix="/api/escalations", tags=["Escalations (Support Agent · Gmail)"])


@router.post("", response_model=EscalationTicket, status_code=status.HTTP_201_CREATED,
             summary="Hand the conversation to a human (emails the support inbox)")
def create_escalation(body: EscalationRequest):
    return escalation_service.create_escalation(body)


@router.get("", response_model=list[EscalationTicket], summary="List tickets")
def list_escalations(email: str | None = Query(None)):
    return escalation_service.list_escalations(email)


@router.get("/{ticket_id}", response_model=EscalationTicket, summary="Get one ticket")
def get_escalation(ticket_id: str):
    return escalation_service.get_escalation(ticket_id)
