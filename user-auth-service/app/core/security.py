from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.errors import ForbiddenError, InvalidCredentialsError
from app.db.database import get_db
from app.db.models import Role, User
from app.services.auth_service import AuthService
from app.services.jwt_service import JwtService
from app.services.social_login_service import SocialLoginService
from app.services.user_events import UserEventPublisher

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)

# One key pair for the whole life of the service. It is made once, here, and not for each request.
jwt_service = JwtService(settings.jwt_expire_seconds, settings.jwt_issuer, settings.jwt_audience)


def get_auth_service(request: Request, db: AsyncSession = Depends(get_db)) -> AuthService:
    return AuthService(db, jwt_service, UserEventPublisher(request.app.state.producer))


def get_social_login_service(db: AsyncSession = Depends(get_db)) -> SocialLoginService:
    return SocialLoginService(db)


async def get_current_user(
    token: str | None = Depends(oauth2_scheme),
    service: AuthService = Depends(get_auth_service),
) -> User:
    if token is None:
        raise InvalidCredentialsError("Not authenticated")
    return await service.user_from_token(token)


def require_role(*roles: Role):
    def check(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise ForbiddenError("You are not allowed to do this")
        return user

    return check
