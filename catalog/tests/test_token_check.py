"""The catalog checks the token itself: signature, issuer, audience, end time, and role. The key list comes from a small server on this computer."""
import httpx
import jwt
import pytest
from jwt import PyJWKClient

from app.core import security
from app.db.database import get_db
from app.main import app
from tests.token_helpers import KeyList, jwk_of, make_token, new_key

NEW_PRODUCT = {"title": "Mascara", "price": "9.99", "stock": 3, "category": "beauty"}


@pytest.fixture(scope="module")
def key():
    return new_key()


@pytest.fixture
def key_list(key, monkeypatch):
    server = KeyList()
    server.keys = [jwk_of(key, "key-1")]
    monkeypatch.setattr(security, "keys", PyJWKClient(server.url))  # a new client for each test: nothing is kept from the test before
    yield server
    server.close()


@pytest.fixture
async def shop(engine, key_list):
    """The shop with its real token check (nothing is faked), and a real MySQL under it."""
    from sqlalchemy.ext.asyncio import async_sessionmaker

    sessions = async_sessionmaker(engine, expire_on_commit=False)

    async def get_test_db():
        async with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = get_test_db
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        yield client
    app.dependency_overrides.clear()


async def create(shop, token=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return await shop.post("/api/v1/products", json=NEW_PRODUCT, headers=headers)


# --- the status table of the class ----------------------------------------------------------------------------

async def test_reading_is_open_and_needs_no_token(shop):
    assert (await shop.get("/api/v1/products")).status_code == 200


async def test_no_token_is_401_and_the_answer_says_a_bearer_token_is_needed(shop):
    response = await create(shop)

    assert response.status_code == 401 and response.headers["www-authenticate"] == "Bearer"


async def test_a_customer_is_403_and_an_admin_is_201(shop, key):
    assert (await create(shop, make_token(key, role="CUSTOMER"))).status_code == 403
    assert (await create(shop, make_token(key, role="ADMIN"))).status_code == 201


# --- break it ---------------------------------------------------------------------------------------------------

async def test_a_token_that_we_signed_ourselves_with_a_shared_secret_is_401(shop):
    forged = make_token("my-own-secret-my-own-secret-123456", role="ADMIN", algorithm="HS256")

    assert (await create(shop, forged)).status_code == 401


async def test_a_token_with_the_right_key_name_but_another_private_key_is_401(shop):
    forged = make_token(new_key(), kid="key-1", role="ADMIN")

    assert (await create(shop, forged)).status_code == 401


async def test_a_token_that_says_no_signature_is_needed_is_401(shop):
    unsigned = jwt.encode({"sub": "7", "role": "ADMIN", "iss": "userauthservice", "aud": "shopnest-api", "exp": 4102444800}, None, algorithm="none", headers={"kid": "key-1"})

    assert (await create(shop, unsigned)).status_code == 401


@pytest.mark.parametrize("changes", [{"aud": "payments-api"}, {"iss": "someone-else"}, {"aud": None}, {"exp": None}, {"sub": None}],
                         ids=["another audience", "another issuer", "no audience", "no end time", "no sub"])
async def test_a_token_with_a_wrong_or_missing_claim_is_401_even_with_a_good_signature(shop, key, changes):
    assert (await create(shop, make_token(key, role="ADMIN", **changes))).status_code == 401


async def test_a_token_that_ended_5_seconds_ago_is_401_at_once_because_pyjwt_has_no_clock_gap(shop, key):
    import time

    ended = make_token(key, role="ADMIN", exp=int(time.time()) - 5)

    assert (await create(shop, ended)).status_code == 401


# --- the key list ---------------------------------------------------------------------------------------------------

async def test_the_key_list_is_read_once_and_kept(shop, key, key_list):
    for _ in range(5):
        await create(shop, make_token(key, role="ADMIN"))

    assert key_list.hits == 1


async def test_a_token_that_was_checked_once_still_works_after_the_auth_service_is_stopped(shop, key, key_list):
    assert (await create(shop, make_token(key, role="ADMIN"))).status_code == 201

    key_list.close()

    assert (await create(shop, make_token(key, role="ADMIN"))).status_code == 201


async def test_when_the_key_list_cannot_be_read_the_answer_is_503_and_not_401(shop, key, key_list):
    key_list.close()  # the auth service is down, and the catalog has never read its keys

    response = await create(shop, make_token(key, role="ADMIN"))

    assert response.status_code == 503 and response.headers["retry-after"] == "10"


async def test_after_a_restart_of_the_auth_service_the_new_key_is_found_when_the_list_is_read_again(shop, key, key_list, monkeypatch):
    monkeypatch.setattr(security, "keys", PyJWKClient(key_list.url, cooldown_duration=0))
    assert (await create(shop, make_token(key, role="ADMIN"))).status_code == 201
    restarted = new_key()  # the auth service made a new key pair, with a new name
    key_list.keys = [jwk_of(restarted, "key-2")]

    assert (await create(shop, make_token(restarted, kid="key-2", role="ADMIN"))).status_code == 201
    assert key_list.hits == 2


async def test_with_the_default_cooldown_a_new_key_waits_up_to_30_seconds(shop, key, key_list):
    assert (await create(shop, make_token(key, role="ADMIN"))).status_code == 201
    restarted = new_key()
    key_list.keys = [jwk_of(restarted, "key-2")]

    assert (await create(shop, make_token(restarted, kid="key-2", role="ADMIN"))).status_code == 401  # PyJWT does not read the list again so soon
    assert key_list.hits == 1
