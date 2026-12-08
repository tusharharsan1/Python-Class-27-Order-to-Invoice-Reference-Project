from typing import Annotated

from authlib.integrations.base_client import OAuthError
from fastapi import APIRouter, Depends, Request
from fastapi.security import OAuth2PasswordRequestForm
from joserfc.errors import JoseError

from app.core.errors import LoginFailedError
from app.core.oauth import oauth
from app.core.security import get_auth_service, get_social_login_service
from app.schemas.auth import Credentials, TokenOut, UserOut
from app.services.auth_service import AuthService
from app.services.social_login_service import SocialLoginService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/signup", response_model=UserOut, status_code=201, summary="Create an account")
async def signup(data: Credentials, service: AuthService = Depends(get_auth_service)):
    return await service.signup(data)


@router.post("/login", response_model=TokenOut, summary="Log in and get a token")
async def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    service: AuthService = Depends(get_auth_service),
):
    token = await service.login(form.username, form.password)
    return {"access_token": token}


@router.get("/google/login", summary="Continue with Google")
async def google_login(request: Request):
    return await oauth.google.authorize_redirect(request, str(request.url_for("google_callback")))


@router.get("/google/callback", response_model=TokenOut, include_in_schema=False)
async def google_callback(
    request: Request,
    social: SocialLoginService = Depends(get_social_login_service),
    service: AuthService = Depends(get_auth_service),
):
    try:
        token = await oauth.google.authorize_access_token(request)
    except (OAuthError, JoseError) as error:  # a made-up state, a code that was used, an ID token that does not fit
        raise LoginFailedError(f"Google login failed: {error.error}")
    person = token["userinfo"]  # Google says who this is. The key is "sub", the person's id at Google.
    user = await social.find_or_create("google", person["sub"])
    return {"access_token": service.jwt_service.create_token(user)}
