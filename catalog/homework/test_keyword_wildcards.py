import pytest

from tests.conftest import client, engine, test_database_url  # noqa: F401  (the fixtures of the tests folder)
from tests.test_products_real_db import create

pytestmark = pytest.mark.db


async def test_a_percent_sign_in_the_keyword_means_a_percent_sign(client):
    await create(client, title="100% Cotton Shirt")
    await create(client, title="Pen")

    response = await client.get("/api/v1/products?keyword=%25")  # %25 is the % sign in a web address

    assert [product["title"] for product in response.json()] == ["100% Cotton Shirt"]


async def test_an_underscore_in_the_keyword_means_an_underscore(client):
    await create(client, title="Tea_Bag")
    await create(client, title="Tea Bag")

    response = await client.get("/api/v1/products?keyword=a_B")

    assert [product["title"] for product in response.json()] == ["Tea_Bag"]
