from fastapi import APIRouter, Depends

from app.core.security import get_auth_service, get_current_user, require_role
from app.db.models import Role, User
from app.schemas.auth import UserOut
from app.services.auth_service import AuthService

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserOut, summary="Who am I?")
async def read_me(user: User = Depends(get_current_user)):
    return user


@router.get("", response_model=list[UserOut], summary="All users (admins only)")
async def list_users(
    admin: User = Depends(require_role(Role.ADMIN)),
    service: AuthService = Depends(get_auth_service),
):
    return await service.list_users()
