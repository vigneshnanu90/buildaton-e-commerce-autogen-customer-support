"""Human escalation: save a ticket to escalations.xlsx and email the support inbox through Gmail.

Without Gmail credentials (GMAIL_USER / GMAIL_APP_PASSWORD) the ticket is saved with status "queued".
"""

import logging
import smtplib
from email.message import EmailMessage

from app.config import get_settings
from app.errors import NotFoundError
from app.schemas.escalations import EscalationRequest, EscalationTicket
from app.storage.stores import escalations_store
from app.utils import digits, now_iso

log = logging.getLogger(__name__)
EXPECTED_RESPONSE = "within 24 hours"


def _send_gmail(ticket_id: str, req: EscalationRequest) -> None:
    s = get_settings()
    msg = EmailMessage()
    msg["Subject"] = f"[{ticket_id}] {req.subject}"
    msg["From"] = s.gmail_user
    msg["To"] = s.support_inbox or s.gmail_user
    msg["Reply-To"] = req.email
    msg.set_content(
        f"New escalation {ticket_id}\n\n"
        f"Customer: {req.name} <{req.email}>\n"
        f"Order: {req.order_id or '-'}\n"
        f"Conversation: {req.conversation_id or '-'}\n\n"
        f"{req.message}\n"
    )
    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as smtp:
        smtp.login(s.gmail_user, s.gmail_app_password.replace(" ", ""))  # Google shows it as "abcd efgh ijkl mnop"
        smtp.send_message(msg)


def create_escalation(req: EscalationRequest) -> EscalationTicket:
    settings = get_settings()
    ticket_id = "ESC-" + digits(6)
    status, error = "queued", None
    if settings.gmail_enabled:
        try:
            _send_gmail(ticket_id, req)
            status = "sent"
        except Exception as e:  # keep the ticket even if email fails
            log.warning("Gmail escalation %s failed: %s", ticket_id, e)
            error = str(e)[:500]

    ticket = EscalationTicket(ticket_id=ticket_id, status=status, created_at=now_iso(), expected_response=EXPECTED_RESPONSE)
    with escalations_store().transaction() as tx:
        tx.table("tickets").append({**req.model_dump(), **ticket.model_dump(), "error": error})
    return ticket


def _to_ticket(row: dict) -> EscalationTicket:
    return EscalationTicket(**{k: row[k] for k in EscalationTicket.model_fields if k in row})


def get_escalation(ticket_id: str) -> EscalationTicket:
    with escalations_store().transaction() as tx:
        row = tx.table("tickets").first(ticket_id=ticket_id.strip().upper())
    if not row:
        raise NotFoundError(f"Ticket {ticket_id} not found")
    return _to_ticket(row)


def list_escalations(email: str | None = None) -> list[EscalationTicket]:
    with escalations_store().transaction() as tx:
        rows = tx.table("tickets").all()
    if email:
        rows = [r for r in rows if str(r.get("email", "")).lower() == email.strip().lower()]
    return [_to_ticket(r) for r in sorted(rows, key=lambda r: r["created_at"], reverse=True)]
