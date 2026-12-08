from fastapi import APIRouter

from app.users import PROFILES, Profile, current_user

router = APIRouter(prefix="/api/users", tags=["Test users"])


@router.get("", response_model=list[Profile], summary="The 10 test profiles (send one as the X-User-Id header)")
def list_users():
    return PROFILES


@router.get("/me", response_model=Profile, summary="The profile this request acts for")
def me():
    return current_user()
