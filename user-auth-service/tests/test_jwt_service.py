import time

import jwt
import pytest

from app.db.models import Role, User
from app.services.jwt_service import JwtService


def make_service(seconds=900, issuer="userauthservice", audience="shopnest-api"):
    return JwtService(seconds, issuer, audience)


def sara(role=Role.CUSTOMER):
    return User(id=7, email="sara@shopnest.com", role=role)


def test_a_token_has_the_key_name_in_the_header_and_the_claims_that_the_catalog_needs():
    service = make_service()
    token = service.create_token(sara(Role.ADMIN))

    header = jwt.get_unverified_header(token)
    claims = jwt.decode(token, options={"verify_signature": False})

    assert header["alg"] == "RS256" and header["kid"] == service.key_id
    assert claims["sub"] == "7" and claims["role"] == "ADMIN"
    assert claims["iss"] == "userauthservice" and claims["aud"] == "shopnest-api"
    assert claims["exp"] - claims["iat"] == 15 * 60


def test_the_public_key_from_the_key_list_checks_the_token_and_nothing_else_is_needed():
    service = make_service()
    token = service.create_token(sara())

    jwk = service.public_jwk()
    public_key = jwt.PyJWK.from_dict(jwk).key

    assert set(jwk) >= {"kty", "n", "e", "kid", "use", "alg"} and "d" not in jwk  # no private part
    assert jwt.decode(token, public_key, algorithms=["RS256"], audience="shopnest-api", issuer="userauthservice")["sub"] == "7"


def test_our_own_check_refuses_a_wrong_audience_a_wrong_issuer_and_a_token_from_another_key_pair():
    ours = make_service()
    other = make_service()  # another key pair, like another service

    for bad in (make_service(audience="payments-api").create_token(sara()), make_service(issuer="someone-else").create_token(sara()), other.create_token(sara())):
        with pytest.raises(jwt.InvalidTokenError):
            ours.decode_token(bad)


def test_a_token_that_ended_5_seconds_ago_is_refused_at_once_because_pyjwt_has_no_clock_gap():
    service = make_service(seconds=-5)  # ended 5 seconds ago
    token = service.create_token(sara())

    with pytest.raises(jwt.ExpiredSignatureError):
        service.decode_token(token)


def test_a_token_that_we_signed_ourselves_with_a_shared_secret_is_refused():
    service = make_service()
    now = int(time.time())
    forged = jwt.encode({"sub": "1", "role": "ADMIN", "iss": "userauthservice", "aud": "shopnest-api", "exp": now + 3600}, "my-own-secret-my-own-secret-123456", algorithm="HS256")

    with pytest.raises(jwt.InvalidAlgorithmError):
        service.decode_token(forged)


def test_every_service_has_its_own_key_name_and_key():
    first, second = make_service(), make_service()

    assert first.key_id != second.key_id
    assert first.public_jwk()["n"] != second.public_jwk()["n"]
