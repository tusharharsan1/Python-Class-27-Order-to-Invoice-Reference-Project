import json
import uuid
from decimal import Decimal

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.security import current_user
from app.db.models import Order, Product
from app.main import app
from app.services import order_jobs
from app.services.product_cache import ProductCache

ASHA = {"sub": "7", "role": "CUSTOMER"}
LOGIN = {"Authorization": "Bearer any"}  # current_user is replaced in these tests: the header must only be there


def payments(status=201, state="PENDING", sent=None, users=200):
    """A pretend user and payment service: /users/me gives Asha's email, POST gives a link (its body goes into
    sent), GET /internal gives the state."""
    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/users/me"):
            return httpx.Response(users, json={"id": 7, "email": "asha@example.com", "role": "CUSTOMER"})
        if request.method == "POST":
            if sent is not None:
                sent.append(json.loads(request.content))
            return httpx.Response(status, json={"id": "pay-1", "payment_url": "https://checkout.stripe.com/c/pay/cs_test_1"})
        return httpx.Response(200, json={"status": state})
    return httpx.AsyncClient(transport=httpx.MockTransport(answer))


@pytest.fixture
async def shop(client, engine, monkeypatch):
    """The client of conftest, plus Asha's login, our jobs on the test database, and one mouse product with 10."""
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    monkeypatch.setattr(order_jobs, "SessionLocal", sessions)
    app.dependency_overrides[current_user] = lambda: ASHA
    async with sessions() as db, db.begin():
        mouse = Product(title="Wireless Mouse", price=Decimal("499.00"), stock=10)
        db.add(mouse)
    return client, sessions, mouse.id


async def stock_of(sessions, product_id):
    async with sessions() as db:
        return (await db.get(Product, product_id)).stock


async def test_an_order_takes_the_stock_and_refreshes_the_copy_in_redis(shop, redis):
    client, sessions, mouse = shop
    sent = []
    app.state.http = payments(sent=sent)
    answer = await client.post("/api/v1/orders", headers=LOGIN, json={"product_id": str(mouse), "quantity": 2})
    assert answer.status_code == 201
    assert sent[0]["gateway"] == "STRIPE" and sent[0]["amount"] == 99800
    assert answer.json()["amount"] == 99800 and answer.json()["status"] == "RESERVED"
    assert await stock_of(sessions, mouse) == 8
    assert json.loads(await redis.get(f"shopnest:product:{mouse}"))["stock"] == 8
    async with sessions() as db:
        assert (await db.scalars(select(Order))).one().email == "asha@example.com"  # from the user service


async def test_a_stopped_user_service_is_503_and_no_stock_is_taken(shop):
    client, sessions, mouse = shop
    app.state.http = payments(users=503)
    answer = await client.post("/api/v1/orders", headers=LOGIN, json={"product_id": str(mouse), "quantity": 2})
    assert answer.status_code == 503 and await stock_of(sessions, mouse) == 10


async def test_not_enough_stock_is_409_and_the_stock_stays(shop):
    client, sessions, mouse = shop
    app.state.http = payments()
    await client.post("/api/v1/orders", headers=LOGIN, json={"product_id": str(mouse), "quantity": 9})
    answer = await client.post("/api/v1/orders", headers=LOGIN, json={"product_id": str(mouse), "quantity": 2})
    assert answer.status_code == 409 and answer.json()["error"]["message"] == "Only 1 left of Wireless Mouse"
    assert await stock_of(sessions, mouse) == 1


async def test_payment_service_down_gives_the_stock_back(shop):
    client, sessions, mouse = shop
    app.state.http = payments(status=502)
    answer = await client.post("/api/v1/orders", headers=LOGIN, json={"product_id": str(mouse), "quantity": 2})
    assert answer.status_code == 503
    assert await stock_of(sessions, mouse) == 10


async def test_a_cancel_gives_the_stock_back_only_once(shop, redis):
    client, sessions, mouse = shop
    app.state.http = payments()
    order_id = (await client.post("/api/v1/orders", headers=LOGIN,
                                  json={"product_id": str(mouse), "quantity": 2})).json()["id"]
    order_id = uuid.UUID(order_id)
    cache = ProductCache(redis)
    await order_jobs.finish(order_id, "CANCELLED", "Payment failed", cache)
    await order_jobs.finish(order_id, "CANCELLED", "Payment failed", cache)  # the checker and a retry, both
    assert await stock_of(sessions, mouse) == 10


class FakeProducer:
    def __init__(self):
        self.sent = []

    async def send_and_wait(self, topic, key, value):
        self.sent.append((topic, key, json.loads(value)))


async def test_paid_order_is_confirmed_and_its_news_is_sent_once(shop, redis):
    client, sessions, mouse = shop
    app.state.http = payments()
    await client.post("/api/v1/orders", headers=LOGIN, json={"product_id": str(mouse), "quantity": 1})
    await order_jobs.check_orders(payments(state="PAID"), ProductCache(redis))
    producer = FakeProducer()
    assert await order_jobs.send_finished_orders(producer) == 1
    assert await order_jobs.send_finished_orders(producer) == 0  # sent_at is set, so nothing goes twice
    topic, _, event = producer.sent[0]
    assert topic == "orders" and event["type"] == "order.confirmed" and event["event_id"].endswith(":CONFIRMED")
    async with sessions() as db:
        assert (await db.scalars(select(Order.status))).one() == "CONFIRMED"


async def test_no_answer_from_payments_never_cancels(shop, redis, monkeypatch):
    client, sessions, mouse = shop
    app.state.http = payments()
    await client.post("/api/v1/orders", headers=LOGIN, json={"product_id": str(mouse), "quantity": 1})
    monkeypatch.setattr(order_jobs, "utc_now", lambda: order_jobs.datetime(2099, 1, 1))  # long after the hold

    async def nobody(*_):
        return None
    monkeypatch.setattr(order_jobs, "payment_state", nobody)
    await order_jobs.check_orders(None, ProductCache(redis))
    async with sessions() as db:
        assert (await db.scalars(select(Order.status))).one() == "RESERVED"  # Asha may have paid: we wait
