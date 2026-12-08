# ShopNest user service

This is the user service of the class "OAuth 2.0 in ShopNest", and the Kafka class added one thing: a signup sends the event `user.registered`. The service now needs a running Kafka to start (`KAFKA_SERVERS`, `localhost:9092` if you say nothing). See the README one folder up for that part.

## What the OAuth class changed

| File | What |
|---|---|
| `app/core/oauth.py` (new) | Authlib: the login `google` (scope `openid email profile`, PKCE `S256`) |
| `app/core/config.py` | `google_client_id`, `google_client_secret`, `session_secret`; the token settings are `jwt_expire_seconds`, `jwt_issuer`, `jwt_audience`; **no more `jwt_secret`** |
| `app/main.py` | `SessionMiddleware` (keeps `state`, `nonce` and the PKCE verifier), and `GET /.well-known/jwks.json` (the public key) |
| `app/routers/auth.py` | `GET /api/v1/auth/google/login` and `.../google/callback`; **`validate-token` is gone** |
| `app/services/social_login_service.py` (new) | `find_or_create(provider, provider_user_id)`: never by email, always CUSTOMER |
| `app/services/jwt_service.py` | RS256, a key pair made once at start, `kid`, `iss`, `aud`, `iat`, `exp`, `public_jwk()` |
| `app/db/models.py`, `migrations/versions/*_add_provider_columns.py` | `provider`, `provider_user_id` (unique together, with a **name**), `email` and `password_hash` can be empty |
| `app/services/auth_service.py` | a person with no password cannot log in with a password (401, not 500) |

## Run it
```bash
export DATABASE_URL=mysql+asyncmy://root:<password>@127.0.0.1:3306/userauthservice
export GOOGLE_CLIENT_ID=...        # your Google client
read -rs GOOGLE_CLIENT_SECRET; export GOOGLE_CLIENT_SECRET     # paste it, then Enter. Never put it in a file.
export SESSION_SECRET=$(openssl rand -hex 32)
alembic upgrade head
uvicorn app.main:app --port 8001   # one worker: every worker would have its own key pair
```
Open `http://localhost:8001/api/v1/auth/google/login` (**localhost**, not 127.0.0.1). The redirect address `http://localhost:8001/api/v1/auth/google/callback` must be in your Google client.

## Test it (23 tests, a real MySQL test database `<name>_test`)
```bash
pip install -r requirements-dev.txt
export GOOGLE_CLIENT_ID=fake-id GOOGLE_CLIENT_SECRET=fake-secret SESSION_SECRET=$(openssl rand -hex 32)   # the tests never call Google
pytest -q
```
`tests/fake_google.py` is a pretend Google (the settings page, the key list and the token address, answered by a mock transport). **Authlib 1.9.9 uses the package `httpx2`**, so `respx`, which fakes `httpx`, cannot fake it. `migrations/env.py` takes `alembic -x db=<name>` so that the tests can build their own database.
