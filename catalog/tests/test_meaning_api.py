import json

import pytest
import respx
from sqlalchemy import text

from app.main import app
from app.services.embedding_client import MODEL, URL, EmbeddingClient

pytestmark = pytest.mark.db
EMBED = f"{URL}/models/{MODEL}:batchEmbedContents"
MEANING = "/api/v1/products/search/meaning"


@pytest.fixture
async def shop(client, engine):
    for title, numbers in [("Mascara", [1, 9, 0]), ("Phone Charger", [9, 0, 1]), ("Lipstick", [0, 7, 1])]:
        await client.post("/api/v1/products", json={"title": title, "price": "5.00", "stock": 5})
        async with engine.begin() as connection:
            await connection.execute(text("UPDATE product SET embedding = :e WHERE title = :t"), {"e": json.dumps(numbers), "t": title})
    app.state.embedder = EmbeddingClient("test-key")
    yield client
    await app.state.embedder.close()


@respx.mock
async def test_the_closest_products_come_first(shop):
    respx.post(EMBED).respond(json={"embeddings": [{"values": [0, 8, 0]}]})

    hits = (await shop.get(MEANING, params={"query": "make my eyes look bigger"})).json()

    assert [hit["title"] for hit in hits] == ["Mascara", "Lipstick", "Phone Charger"]
    assert hits[0]["score"] == 0.99


@respx.mock
async def test_when_the_numbers_service_fails_the_plain_search_answers(shop):
    respx.post(EMBED).respond(403)

    hits = (await shop.get(MEANING, params={"query": "lipstick"})).json()

    assert hits == [{"title": "Lipstick", "score": None}]


async def test_a_meaning_search_needs_a_query(shop):
    assert (await shop.get(MEANING)).status_code == 422
