import jwt

from app.core.security import jwt_service


async def sign_up_and_log_in(client, email="sara@shopnest.com"):
    await client.post("/api/v1/auth/signup", json={"email": email, "password": "Password123"})
    response = await client.post("/api/v1/auth/login", data={"username": email, "password": "Password123"})
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


async def test_the_key_list_has_one_public_key_and_it_checks_our_token(client, engine):
    token = await sign_up_and_log_in(client)

    keys = (await client.get("/.well-known/jwks.json")).json()["keys"]

    assert len(keys) == 1 and keys[0]["kid"] == jwt.get_unverified_header(token)["kid"] and "d" not in keys[0]
    claims = jwt.decode(token, jwt.PyJWK.from_dict(keys[0]).key, algorithms=["RS256"], audience="shopnest-api", issuer="userauthservice")
    assert claims["role"] == "CUSTOMER"


async def test_a_password_login_gives_a_token_that_users_me_accepts(client, engine):
    token = await sign_up_and_log_in(client)

    me = await client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {token}"})

    assert me.status_code == 200 and me.json()["email"] == "sara@shopnest.com"


async def test_the_old_validate_token_address_is_gone(client, engine):
    token = await sign_up_and_log_in(client)

    response = await client.get("/api/v1/auth/validate-token", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 404


async def test_a_customer_is_not_allowed_to_list_users(client, engine):
    token = await sign_up_and_log_in(client)

    response = await client.get("/api/v1/users", headers={"Authorization": f"Bearer {token}"})

    assert response.status_code == 403


async def test_the_service_has_one_key_pair_and_not_one_for_each_request(client, engine):
    first = (await client.get("/.well-known/jwks.json")).json()["keys"][0]["kid"]
    second = (await client.get("/.well-known/jwks.json")).json()["keys"][0]["kid"]

    assert first == second == jwt_service.key_id
