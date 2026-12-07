"""Test users and the "who is asking" context for each request.

There is no login in this demo: the UI sends the chosen profile in the `X-User-Id` header (u01 … u10).
`UserContextMiddleware` resolves it once per request and stores it in a ContextVar, so every service
(orders, cart, escalations, attachments) and every agent tool reads the same user without it being
passed around, and two requests for different users running at the same time never see each other's
data. Without the header the request is for DEFAULT_USER_ID (Alex, the original demo customer).
"""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from pydantic import BaseModel
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.config import get_settings

USER_HEADER = "x-user-id"


class Profile(BaseModel):
    user_id: str
    name: str
    email: str
    city: str
    address: str
    avatar: str  # an emoji, shown in the UI's profile menu


PROFILES: list[Profile] = [
    Profile(user_id="u01", name="Alex", email="alex@example.com", city="London",
            address="221B Baker Street, London", avatar="🧑"),
    Profile(user_id="u02", name="Priya Sharma", email="priya@example.com", city="Bengaluru",
            address="14 MG Road, Bengaluru", avatar="👩"),
    Profile(user_id="u03", name="Marcus Lee", email="marcus@example.com", city="Toronto",
            address="88 King Street West, Toronto", avatar="👨"),
    Profile(user_id="u04", name="Sofia Rossi", email="sofia@example.com", city="Milan",
            address="Via Roma 12, Milan", avatar="👩‍🦰"),
    Profile(user_id="u05", name="Daniel Okafor", email="daniel@example.com", city="Lagos",
            address="5 Admiralty Way, Lagos", avatar="👨🏿"),
    Profile(user_id="u06", name="Emma Johansson", email="emma@example.com", city="Stockholm",
            address="Drottninggatan 40, Stockholm", avatar="👱‍♀️"),
    Profile(user_id="u07", name="Kenji Tanaka", email="kenji@example.com", city="Tokyo",
            address="2-1 Dogenzaka, Shibuya, Tokyo", avatar="🧑‍💻"),
    Profile(user_id="u08", name="Olivia Brown", email="olivia@example.com", city="New York",
            address="350 Fifth Avenue, New York", avatar="👩‍🎤"),
    Profile(user_id="u09", name="Lucas Silva", email="lucas@example.com", city="São Paulo",
            address="Avenida Paulista 1000, São Paulo", avatar="🧔"),
    Profile(user_id="u10", name="Aisha Khan", email="aisha@example.com", city="Dubai",
            address="12 Sheikh Zayed Road, Dubai", avatar="👩‍🦱"),
]
_BY_ID = {p.user_id: p for p in PROFILES}


def get_profile(user_id: str) -> Profile | None:
    return _BY_ID.get(user_id.strip().lower())


def default_profile() -> Profile:
    return _BY_ID.get(get_settings().default_user_id, PROFILES[0])


_current: ContextVar[Profile | None] = ContextVar("current_user", default=None)


def current_user() -> Profile:
    """The user this request (or agent tool call) acts for."""
    return _current.get() or default_profile()


@contextmanager
def use_user(profile: Profile) -> Iterator[Profile]:
    """Act as `profile` inside the block (requests, agent tools running in another thread, tests)."""
    token = _current.set(profile)
    try:
        yield profile
    finally:
        _current.reset(token)


class UserContextMiddleware:
    """Pure ASGI middleware: sets the request's user before routing, in the same task as the endpoint,
    so the ContextVar reaches async endpoints and the threadpool that runs the sync ones."""

    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        raw = next((v.decode("latin-1") for k, v in scope["headers"] if k == USER_HEADER.encode()), "").strip()
        profile = get_profile(raw) if raw else default_profile()
        if profile is None:
            known = ", ".join(_BY_ID)
            await JSONResponse({"detail": f"Unknown user '{raw}'. Use one of: {known}"}, status_code=400)(scope, receive, send)
            return
        with use_user(profile):
            await self.app(scope, receive, send)
