import pytest

from tests.conftest import client, engine, test_database_url  # noqa: F401  (the fixtures of the tests folder)

pytestmark = pytest.mark.db


async def test_a_price_too_big_for_the_column_is_refused(client):
    response = await client.post("/api/v1/products", json={"title": "Gold", "price": "100000000000000000.00", "stock": 1})  # 18 digits before the point

    assert response.status_code == 422
