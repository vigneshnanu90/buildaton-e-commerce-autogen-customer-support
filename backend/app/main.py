"""NovaShop Support API.

    UI ──► FastAPI ──► Managing Agent ──┬─► Order Agent   (cart: append · orders: .xlsx)
                                        └─► Support Agent (FAQ docs · Gmail escalation)

Run:  uvicorn app.main:app --reload --port 8000   (docs at /docs)
"""

import logging
import re
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import seed
from app.config import get_settings
from app.errors import ConflictError, NotFoundError, StoreUnavailableError
from app.routers import cart, chat, escalations, faqs, orders
from app.services import faq_service

log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(_: FastAPI):
    written = seed.ensure_data()
    if written:
        log.info("Seeded sample data: %s", ", ".join(written))
    try:  # build/refresh the FAQ vector index now, so the first chat message doesn't wait for it
        s = faq_service.stats()
        log.info("FAQ knowledge base: %d answers (%d learned), %d indexed with %s", s.total, s.learned, s.indexed, s.embedder)
    except Exception:
        log.exception("FAQ vector index not built; search falls back to keywords until it is")
    settings = get_settings()
    if settings.gmail_enabled and not re.fullmatch(r"[a-zA-Z]{16}", settings.gmail_app_password.replace(" ", "")):
        log.warning("GMAIL_APP_PASSWORD doesn't look like a Gmail app password (16 letters). Gmail refuses the "
                    "normal account password: create one at https://myaccount.google.com/apppasswords "
                    "(needs 2-Step Verification). Until then escalation tickets are saved but not emailed.")
    yield


app = FastAPI(
    title="NovaShop Support API",
    version="0.2.0",
    description="Orders, cart, FAQ documents, escalations and chat for the e-commerce support agents.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _error(status: int):
    async def handler(_: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(status_code=status, content={"detail": str(exc)})
    return handler


app.add_exception_handler(NotFoundError, _error(404))
app.add_exception_handler(ConflictError, _error(409))
app.add_exception_handler(StoreUnavailableError, _error(503))

for r in (chat.router, orders.router, cart.router, faqs.router, escalations.router):
    app.include_router(r)


@app.get("/health", tags=["Health"])
def health():
    return {"status": "ok"}
