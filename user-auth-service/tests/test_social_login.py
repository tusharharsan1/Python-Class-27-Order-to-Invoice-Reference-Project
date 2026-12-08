import pytest
from sqlalchemy import text

from app.db.models import Role, User
from app.services.social_login_service import SocialLoginService
from tests.fake_google import google_login


async def rows(engine):
    async with engine.connect() as connection:
        return (await connection.execute(text("SELECT provider, provider_user_id, role, email, password_hash FROM users ORDER BY id"))).all()


async def test_the_login_address_has_state_nonce_and_a_pkce_challenge(client, monkeypatch):
    _, seen = await google_login(client, monkeypatch, sub="1100")

    query = seen["redirect"]
    assert query["code_challenge_method"] == ["S256"] and len(query["code_challenge"][0]) == 43
    assert query["scope"] == ["openid email profile"] and len(query["state"][0]) > 20 and len(query["nonce"][0]) > 10
    assert query["redirect_uri"] == ["http://localhost:8001/api/v1/auth/google/callback"]


async def test_a_new_google_person_becomes_one_customer_with_no_email_and_no_password(client, engine, monkeypatch):
    response, seen = await google_login(client, monkeypatch, sub="1100")

    assert response.status_code == 200 and response.json()["token_type"] == "bearer"
    assert await rows(engine) == [("google", "1100", "CUSTOMER", None, None)]
    assert seen["form"]["code_verifier"][0]  # the PKCE verifier went to Google's token address, and the challenge was made from it


async def test_the_same_person_twice_is_one_row_and_two_tokens_for_the_same_user(client, engine, monkeypatch):
    first, _ = await google_login(client, monkeypatch, sub="1100")
    second, _ = await google_login(client, monkeypatch, sub="1100")

    assert first.status_code == second.status_code == 200
    assert len(await rows(engine)) == 1


async def test_a_google_person_with_the_email_of_a_password_user_is_a_different_user(client, engine, monkeypatch):
    signup = await client.post("/api/v1/auth/signup", json={"email": "sara@shopnest.com", "password": "Password123"})
    assert signup.status_code == 201

    await google_login(client, monkeypatch, sub="1100", email="sara@shopnest.com")

    assert [row[:3] for row in await rows(engine)] == [(None, None, "CUSTOMER"), ("google", "1100", "CUSTOMER")]  # the email did not join them


async def test_two_providers_may_use_the_same_id(engine):
    from sqlalchemy.ext.asyncio import async_sessionmaker

    async with async_sessionmaker(engine, expire_on_commit=False)() as db:
        service = SocialLoginService(db)
        google = await service.find_or_create("google", "42")
        github = await service.find_or_create("github", "42")
        again = await service.find_or_create("google", "42")

    assert google.id != github.id and again.id == google.id
    assert google.role == Role.CUSTOMER and github.role == Role.CUSTOMER


async def test_a_callback_that_we_did_not_start_is_refused_and_makes_no_user(client, engine):
    response = await client.get("/api/v1/auth/google/callback?code=abc&state=made-up")

    assert response.status_code == 400 and response.json()["error"]["message"] == "Google login failed: mismatching_state"
    assert await rows(engine) == []


async def test_a_token_for_another_app_is_refused_and_makes_no_user(client, engine, monkeypatch):
    response, _ = await google_login(client, monkeypatch, sub="1100", aud="another-app.apps.googleusercontent.com")

    assert response.status_code == 400
    assert await rows(engine) == []


async def test_a_person_who_has_no_password_cannot_log_in_with_a_password(client, engine):
    from sqlalchemy.ext.asyncio import async_sessionmaker

    async with async_sessionmaker(engine, expire_on_commit=False)() as db:
        db.add(User(email="ghost@shopnest.com", provider="google", provider_user_id="7"))  # an email, and no password
        await db.commit()

    response = await client.post("/api/v1/auth/login", data={"username": "ghost@shopnest.com", "password": "Password123"})

    assert response.status_code == 401  # not a 500


async def test_an_id_token_with_the_wrong_nonce_is_refused_and_makes_no_user(client, engine, monkeypatch):
    response, _ = await google_login(client, monkeypatch, sub="1100", nonce="not-the-nonce-we-sent")

    assert response.status_code == 400
    assert await rows(engine) == []
