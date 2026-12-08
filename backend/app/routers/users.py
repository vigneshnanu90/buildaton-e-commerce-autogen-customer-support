from fastapi import APIRouter

from app.users import Profile, ProfileUpdate, current_user, profiles, update_profile

router = APIRouter(prefix="/api/users", tags=["Test users"])


@router.get("", response_model=list[Profile], summary="The customer profiles in customers.xlsx (send one as X-User-Id)")
def list_users():
    return profiles()


@router.get("/me", response_model=Profile, summary="The profile this request acts for")
def me():
    return current_user()


@router.patch("/me", response_model=Profile,
              summary="Change your name, city or address (saved to customers.xlsx; the email can't change)")
def update_me(body: ProfileUpdate):
    return update_profile(current_user().user_id, body)
