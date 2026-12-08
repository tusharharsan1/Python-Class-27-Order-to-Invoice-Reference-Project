"""A token with a good signature but no role: the answer must be 401, and not a crash. The fixtures are in test_token_check.py."""
from tests.test_token_check import create, key, key_list, shop  # noqa: F401  (pytest finds the fixtures by their names)
from tests.token_helpers import make_token


async def test_a_token_with_a_good_signature_but_no_role_is_401_and_not_a_crash(shop, key):
    assert (await create(shop, make_token(key, role=None))).status_code == 401
