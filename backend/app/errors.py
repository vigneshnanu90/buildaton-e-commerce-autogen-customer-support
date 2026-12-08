"""Domain errors raised by services. main.py maps them to HTTP status codes,
so the same services can be called from agents without any FastAPI imports."""


class NotFoundError(Exception):
    """The requested order, cart item, product or ticket does not exist (HTTP 404)."""


class ConflictError(Exception):
    """The request is valid but not allowed in the current state, e.g. cancelling a shipped order (HTTP 409)."""


class StoreUnavailableError(Exception):
    """A data file cannot be read or written, usually because it is open in Excel (HTTP 503)."""


class DetailedConflictError(ConflictError):
    """A 409 that carries data for the caller next to the message (`extra` is added to the JSON body)."""

    def __init__(self, message: str, extra: dict | None = None):
        super().__init__(message)
        self.extra = extra or {}


class OutOfStockError(DetailedConflictError):
    """The product has stock 0. `extra["substitutes"]` lists similar in-stock products from other brands."""


class DuplicateEscalationError(DetailedConflictError):
    """A ticket for the same issue was opened less than ESCALATION_DEDUPE_HOURS ago. `extra["ticket"]` is it."""


class InvalidUploadError(Exception):
    """An attachment was refused: wrong type (415), too large (413) or empty (400)."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status
