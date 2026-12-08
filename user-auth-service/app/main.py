from contextlib import asynccontextmanager

from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware

from app.core.config import settings
from app.core.errors import AppError
from app.core.handlers import handle_app_error
from app.core.kafka import make_producer, make_topic, stop_producer
from app.core.security import jwt_service
from app.routers import auth, users


@asynccontextmanager
async def lifespan(app: FastAPI):
    await make_topic("user.registered")          # a fact, in the past tense
    app.state.producer = await make_producer()   # made once, and every request uses it
    yield
    await stop_producer(app.state.producer)


app = FastAPI(title="ShopNest User Auth Service", lifespan=lifespan)
app.include_router(auth.router, prefix="/api/v1")
app.include_router(users.router, prefix="/api/v1")
app.add_exception_handler(AppError, handle_app_error)
app.add_middleware(SessionMiddleware, secret_key=settings.session_secret)  # keeps state and nonce between the two steps of a login


@app.get("/.well-known/jwks.json", summary="Our public key. Any service can read it and check our tokens.")
async def jwks():
    return {"keys": [jwt_service.public_jwk()]}
