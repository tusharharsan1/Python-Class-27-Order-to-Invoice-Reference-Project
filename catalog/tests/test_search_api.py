import pytest

pytestmark = pytest.mark.db

SEARCH = "/api/v1/products/search"


async def create(client, title, price, description="A thing"):
    response = await client.post("/api/v1/products", json={"title": title, "price": price, "stock": 5})
    assert response.status_code == 201, response.text


async def test_the_post_door_and_the_get_door_give_the_same_page(client):
    await create(client, "Ice Cream", "5.49")
    await create(client, "Hand Cream", "25.00")
    await create(client, "Red Lipstick", "12.99")

    by_body = await client.post(SEARCH, json={"query": "cream", "max_price": 20})
    by_address = await client.get(SEARCH, params={"query": "cream", "max_price": 20})

    assert by_body.status_code == by_address.status_code == 200
    assert by_body.json() == by_address.json()
    assert [item["title"] for item in by_body.json()["items"]] == ["Ice Cream"]


async def test_the_get_door_is_not_taken_by_the_route_for_one_product(client):
    response = await client.get(SEARCH)

    assert response.status_code == 200, "GET /products/search went to /products/{product_id}: the search router must come first"


async def test_an_empty_search_finds_every_product(client):
    for i in range(3):
        await create(client, f"Pen {i}", "2.00")

    page = (await client.post(SEARCH, json={})).json()

    assert page["total"] == 3 and page["total_pages"] == 1


async def test_an_encoded_ampersand_stays_inside_the_word(client):
    await create(client, "Red Pen", "2.00")

    plain = (await client.get(f"{SEARCH}?query=red&lipstick")).json()
    encoded = (await client.get(SEARCH, params={"query": "red&lipstick"})).json()

    assert plain["total"] == 1   # the address said query=red, and a second pair named lipstick
    assert encoded["total"] == 0  # the address said query=red%26lipstick


@pytest.mark.parametrize("address", ["?sort_by=secret", "?size=51", "?page=-1", "?max_price=abc"])
async def test_a_bad_box_is_refused_with_a_reason(client, address):
    response = await client.get(SEARCH + address)

    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"]


async def test_pages_sorted_by_price_show_every_product_once_even_with_ties(client):
    for i in range(120):
        await create(client, f"Pen {i:03}", ["9.99", "19.99", "29.99"][i % 3])

    seen = []
    for page in range(24):
        answer = (await client.get(SEARCH, params={"sort_by": "price", "size": 5, "page": page})).json()
        seen += [item["id"] for item in answer["items"]]

    assert len(seen) == 120 and len(set(seen)) == 120
