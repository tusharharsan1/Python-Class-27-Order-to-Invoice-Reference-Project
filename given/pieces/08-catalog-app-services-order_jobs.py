import asyncio
import logging
from datetime import UTC, datetime

import httpx
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.db.database import SessionLocal
from app.db.models import Order, Product
from app.services import product_mapper
from app.services.product_cache import ProductCache

log = logging.getLogger("uvicorn.error")
GAVE_UP = ("FAILED", "EXPIRED", "CANCELLED")  # the payment will never be paid


def utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


async def finish(order_id, status: str, reason: str | None, cache: ProductCache) -> None:
    """Moves a RESERVED order to CONFIRMED or CANCELLED. A cancel gives the stock back."""
    async with SessionLocal() as db, db.begin():
        order = await db.get(Order, order_id, with_for_update=True)
        if order.status != "RESERVED":
            return  # somebody finished this order first: do nothing twice
        order.status, order.reason = status, reason  # sent_at stays NULL, so the relay will send the event
        if status == "CANCELLED":
            product = await db.get(Product, order.product_id, with_for_update=True,
                                   options=[selectinload(Product.category)])
            product.stock += order.quantity
            await cache.save(product.id, product_mapper.to_dict(product))
    log.info("Order %s is %s", order_id, status)

async def check_orders(http: httpx.AsyncClient, cache: ProductCache) -> None:
    """Asks the payment service about every order that still waits."""
    async with SessionLocal() as db:
        waiting = (await db.scalars(select(Order).where(Order.status == "RESERVED"))).all()
    for order in waiting:
        state = await payment_state(http, order.payment_id) if order.payment_id else None
        if state == "PAID":
            await finish(order.id, "CONFIRMED", None, cache)
        elif state in GAVE_UP:
            await finish(order.id, "CANCELLED", f"Payment {state.lower()}", cache)
        elif order.reserved_until < utc_now() and (state or not order.payment_id):
            await finish(order.id, "CANCELLED", "No payment in time", cache)  # never when we could not ask

async def payment_state(http: httpx.AsyncClient, payment_id: str) -> str | None:
    """PAID, PENDING, FAILED and so on. None when the payment service did not answer."""
    try:
        answer = await http.get(f"{settings.payment_service_url}/api/v1/payments/internal/{payment_id}",
                                headers={"X-Service-Key": settings.service_key})
        answer.raise_for_status()
        return answer.json()["status"]
    except httpx.HTTPError as error:
        log.warning("Could not ask about payment %s: %r", payment_id, error)
        return None

async def run_checker(app) -> None:
    """Every 5 seconds: ask about the waiting orders."""
    while True:
        try:
            await check_orders(app.state.http, ProductCache(app.state.redis))
        except Exception:
            log.exception("The order checker failed. It tries again in 5 seconds.")
        await asyncio.sleep(5)
