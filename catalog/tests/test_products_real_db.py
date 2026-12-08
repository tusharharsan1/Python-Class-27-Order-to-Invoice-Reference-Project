from decimal import Decimal

import pytest
from sqlalchemy import text

pytestmark = pytest.mark.db


async def create(client, **fields):
    body = {"title": "Pen", "price": "2.00", "stock": 5, **fields}
    response = await client.post("/api/v1/products", json=body)
    assert response.status_code == 201, response.text
    return response.json()


async def test_a_product_that_we_create_can_be_read_back(client):
    created = await create(client, title="Lip Gloss", price="5.00", stock=3, category="beauty")

    again = await client.get(f"/api/v1/products/{created['id']}")

    assert again.status_code == 200
    assert again.json()["title"] == "Lip Gloss"
    assert again.json()["category"] == "beauty"


async def test_two_products_in_one_category_use_one_category_row(client, engine):
    await create(client, title="Lip Gloss", category="beauty")
    await create(client, title="Mascara", category="beauty")

    async with engine.connect() as connection:
        count = (await connection.execute(text("SELECT COUNT(*) FROM category"))).scalar_one()

    assert count == 1


async def test_search_by_price_range_returns_the_rows_in_the_range(client):
    await create(client, title="Pen", price="50.00")
    await create(client, title="Lamp", price="150.00")
    await create(client, title="Chair", price="250.00")

    response = await client.get("/api/v1/products?min_price=100&sort_by=price")

    assert [product["title"] for product in response.json()] == ["Lamp", "Chair"]


@pytest.mark.parametrize("price", ["9.99", "10", "0.01"])
async def test_what_a_post_answers_is_what_the_next_get_says(client, price):
    created = await create(client, price=price)

    again = await client.get(f"/api/v1/products/{created['id']}")

    assert Decimal(again.json()["price"]) == Decimal(created["price"])


@pytest.mark.parametrize("price", ["9.999", "9.995", "0.001"])
async def test_a_price_with_more_than_two_decimals_is_refused_and_nothing_is_saved(client, price):
    response = await client.post("/api/v1/products", json={"title": "Pen", "price": price, "stock": 5})

    assert response.status_code == 422
    assert (await client.get("/api/v1/products")).json() == []
