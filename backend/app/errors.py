"""Domain errors raised by services. main.py maps them to HTTP status codes,
so the same services can be called from agents without any FastAPI imports."""


class NotFoundError(Exception):
    """The requested order, cart item, product or ticket does not exist (HTTP 404)."""


class ConflictError(Exception):
    """The request is valid but not allowed in the current state, e.g. cancelling a shipped order (HTTP 409)."""


class StoreUnavailableError(Exception):
    """A data file cannot be read or written, usually because it is open in Excel (HTTP 503)."""
