import time
from decimal import Decimal
from uuid import uuid4

import pytest
from redis.asyncio import from_url
from redis.exceptions import ConnectionError

from app.services.product_cache import ProductCache

PRODUCTS = "/api/v1/products"


@pytest.fixture
def cache(redis):
    return ProductCache(redis)


def a_product():
    return {"id": uuid4(), "title": "Lip Gloss", "description": None, "price": Decimal("5.00"), "stock": 3,
            "image_url": None, "category": "beauty", "low_stock": True}


async def test_what_we_save_is_what_we_get(cache):
    product = a_product()

    await cache.save(product["id"], product)
    saved = await cache.get(product["id"])

    assert {name: saved[name] for name in product} == product  # a Decimal stays a Decimal, and an id stays a UUID


async def test_redis_keeps_readable_json_with_our_prefix(cache, redis):
    product = a_product()

    await cache.save(product["id"], product)

    assert '"title":"Lip Gloss","price":"5.00"' in await redis.get(f"shopnest:product:{product['id']}")


async def test_keys_that_are_saved_together_do_not_end_together(cache, redis):
    ids = [uuid4() for _ in range(40)]
    for product_id in ids:
        await cache.save(product_id, a_product())

    lives = [await redis.ttl(cache.key(product_id)) for product_id in ids]

    assert all(599 <= life < 660 for life in lives)
    assert len(set(lives)) > 5


async def test_an_empty_answer_is_kept_for_a_minute(cache, redis):
    product_id = uuid4()

    assert await cache.get(product_id) is None
    await cache.save(product_id, {})

    assert await cache.get(product_id) == {}
    assert 59 <= await redis.ttl(cache.key(product_id)) <= 60


async def test_when_redis_fails_the_cache_says_i_have_nothing(redis, mocker, caplog):
    broken = ProductCache(redis)
    mocker.patch.object(redis, "execute_command", side_effect=ConnectionError("Redis is gone"))  # every command fails

    assert await broken.get(uuid4()) is None
    await broken.save(uuid4(), a_product())
    await broken.delete(uuid4())
    assert "Redis is gone" in caplog.text


async def test_a_dead_redis_is_told_fast():
    """from_url does not try again by itself. Redis(...) does, and then a dead Redis costs seconds."""
    nobody = from_url("redis://localhost:1/0", socket_connect_timeout=0.2)
    start = time.perf_counter()

    assert await ProductCache(nobody).get(uuid4()) is None
    assert time.perf_counter() - start < 1


@pytest.mark.db
async def test_the_second_read_is_a_hit_and_a_change_deletes_the_key(client, redis):
    product = (await client.post(PRODUCTS, json={"title": "Lip Gloss", "price": "5.00", "stock": 3})).json()
    address, key = f"{PRODUCTS}/{product['id']}", f"shopnest:product:{product['id']}"

    first = (await client.get(address)).json()
    await redis.set(key, (await redis.get(key)).replace("Lip Gloss", "From Redis"))
    assert (await client.get(address)).json() == first | {"title": "From Redis"}

    changed = await client.patch(address, json={"price": "7.77"})
    assert changed.status_code == 200
    assert await redis.exists(key) == 0
    assert (await client.get(address)).json() == first | {"price": "7.77"}


@pytest.mark.db
async def test_an_id_that_does_not_exist_is_a_404_also_from_the_cache(client, redis):
    address = f"{PRODUCTS}/{uuid4()}"

    assert [(await client.get(address)).status_code for _ in range(2)] == [404, 404]
    assert await redis.dbsize() == 1


@pytest.mark.db
async def test_a_wrong_change_is_a_422(client):
    assert (await client.patch(f"{PRODUCTS}/{uuid4()}", json={"price": "-1"})).status_code == 422
