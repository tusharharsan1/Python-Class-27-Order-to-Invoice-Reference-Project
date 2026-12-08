"""A pretend Google, for tests. The login library calls three addresses; this answers them, and anything else is an error.
No call leaves the computer. (Authlib 1.9.9 uses the package httpx2, so respx, which fakes httpx, cannot be used here.)"""
import time
from urllib.parse import parse_qs, urlparse

import httpx2
import jwt
from cryptography.hazmat.primitives.asymmetric import rsa

from app.core.config import settings
from app.core.oauth import oauth

GOOGLE = "https://accounts.google.com"
TOKEN_URL = "https://oauth2.googleapis.com/token"
KEYS_URL = "https://www.googleapis.com/oauth2/v3/certs"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)  # Google's private key. Only the pretend Google has it.


def google_jwk():
    return {**jwt.algorithms.RSAAlgorithm.to_jwk(KEY.public_key(), as_dict=True), "kid": "google-test-key", "alg": "RS256", "use": "sig"}


def make_id_token(sub, nonce, email=None, **changes):
    now = int(time.time())
    claims = {"iss": GOOGLE, "aud": settings.google_client_id, "sub": sub, "name": "Asha Rao", "iat": now, "exp": now + 3600, "nonce": nonce}
    if email:
        claims["email"] = email
    claims.update(changes)
    return jwt.encode(claims, KEY, algorithm="RS256", headers={"kid": "google-test-key"})


def mock_google(monkeypatch, sub, email=None, **changes):
    """Put the pretend Google under our login library. The nonce is the one that our service sent, like Google does."""
    seen = {}

    def answer(request):
        url = str(request.url)
        if url == f"{GOOGLE}/.well-known/openid-configuration":
            return httpx2.Response(200, json={"issuer": GOOGLE, "authorization_endpoint": f"{GOOGLE}/o/oauth2/v2/auth", "token_endpoint": TOKEN_URL,
                                              "jwks_uri": KEYS_URL, "id_token_signing_alg_values_supported": ["RS256"], "code_challenge_methods_supported": ["plain", "S256"]})
        if url == KEYS_URL:
            return httpx2.Response(200, json={"keys": [google_jwk()]})
        if url == TOKEN_URL:
            seen["form"] = parse_qs(request.content.decode())
            return httpx2.Response(200, json={"access_token": "ya29.fake", "token_type": "Bearer", "expires_in": 3599,
                                              "id_token": make_id_token(sub, changes.get("nonce", seen["nonce"]), email, **{k: v for k, v in changes.items() if k != "nonce"})})
        return httpx2.Response(500, text=f"the pretend Google was asked for {url}")

    monkeypatch.setitem(oauth.google.client_kwargs, "transport", httpx2.MockTransport(answer))
    monkeypatch.setattr(oauth.google, "server_metadata", {})  # read the settings page again, from the pretend Google
    return seen


async def google_login(client, monkeypatch, sub, email=None, **changes):
    """The whole login, with a pretend Google: our login address, then the callback with the same state."""
    seen = mock_google(monkeypatch, sub, email, **changes)
    first = await client.get("/api/v1/auth/google/login")
    query = parse_qs(urlparse(first.headers["location"]).query)
    seen["nonce"] = query["nonce"][0]
    seen["redirect"] = query
    return await client.get(f"/api/v1/auth/google/callback?code=fake-code&state={query['state'][0]}"), seen
