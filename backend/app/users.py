"""Test users and the "who is asking" context for each request.

There is no login in this demo: the UI sends the chosen profile in the `X-User-Id` header (u01 … u10).
`UserContextMiddleware` resolves it once per request and stores it in a ContextVar, so every service
(orders, cart, escalations, attachments) and every agent tool reads the same user without it being
passed around, and two requests for different users running at the same time never see each other's
data. Without the header the request is for DEFAULT_USER_ID (Alex, the original demo customer).

The profiles live in data/customers.xlsx (sheet "customers"), seeded from PROFILES below. The app
reads them from there (again only when the file changes, so edits made in Excel show up without a
restart), and PATCH /api/users/me saves a customer's changes back to it.
"""

import threading
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field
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


class ProfileUpdate(BaseModel):
    """What a customer can change. Not the email: it links them to their orders and tickets."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    name: str | None = Field(None, min_length=1, max_length=80)
    city: str | None = Field(None, min_length=1, max_length=60)
    address: str | None = Field(None, min_length=1, max_length=160)


# The sample customers: written to customers.xlsx when it's created (seed.py), and used before it exists.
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
_cache: dict[str, tuple[tuple[int, int], dict[str, Profile]]] = {}  # path -> (file version, profiles)
_cache_lock = threading.Lock()


def _by_id() -> dict[str, Profile]:
    """user_id -> profile, from customers.xlsx; read again only when the file changes."""
    from app.storage.stores import customers_store  # storage imports config; keep users.py light

    store = customers_store()
    try:
        stat = store.path.stat()
    except FileNotFoundError:  # not seeded yet (first start, some tests)
        return {p.user_id: p for p in PROFILES}
    version = (stat.st_mtime_ns, stat.st_size)
    key = str(store.path)
    with _cache_lock:
        hit = _cache.get(key)
        if hit and hit[0] == version:
            return hit[1]
        with store.transaction() as tx:
            rows = tx.table("customers").all()
        profiles = {}
        for r in rows:  # a row without an ID or email (e.g. half-typed in Excel) is skipped
            if r.get("user_id") and r.get("email"):
                values = {f: str(r.get(f) or "").strip() for f in Profile.model_fields}
                values["user_id"] = values["user_id"].lower()
                profiles[values["user_id"]] = Profile(**values)
        _cache[key] = (version, profiles)
        return profiles


def profiles() -> list[Profile]:
    """Every customer profile, in sheet order."""
    return list(_by_id().values())


def get_profile(user_id: str) -> Profile | None:
    return _by_id().get(user_id.strip().lower())


def default_profile() -> Profile:
    by_id = _by_id()
    return by_id.get(get_settings().default_user_id) or next(iter(by_id.values()), PROFILES[0])


def update_profile(user_id: str, changes: ProfileUpdate) -> Profile:
    """Save a customer's changes to customers.xlsx and return the updated profile."""
    from app.errors import NotFoundError
    from app.storage.stores import customers_store

    values = changes.model_dump(exclude_none=True)
    with customers_store().transaction() as tx:
        table = tx.table("customers")
        if not table.first(user_id=user_id):
            raise NotFoundError(f"Customer {user_id} not found.")
        if values:
            table.update({"user_id": user_id}, {**values, "updated_at": datetime.now().isoformat(timespec="seconds")})
    with _cache_lock:
        _cache.clear()  # read the saved file next time, even if its timestamp didn't move
    profile = get_profile(user_id)
    assert profile is not None
    return profile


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
            known = ", ".join(_by_id())
            await JSONResponse({"detail": f"Unknown user '{raw}'. Use one of: {known}"}, status_code=400)(scope, receive, send)
            return
        with use_user(profile):
            await self.app(scope, receive, send)
