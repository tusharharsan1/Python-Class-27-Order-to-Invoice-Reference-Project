import logging
from datetime import UTC, datetime

from sqlalchemy.orm import selectinload

from app.db.database import SessionLocal
from app.db.models import Order, Product
from app.services import product_mapper
from app.services.product_cache import ProductCache

log = logging.getLogger("uvicorn.error")


def utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


async def finish(order_id, status: str, reason: str | None, cache: ProductCache) -> None:
    """Moves a RESERVED order to CONFIRMED or CANCELLED. A cancel gives the stock back."""
    async with SessionLocal() as db, db.begin():
        order = await db.get(Order, order_id, with_for_update=True)
        # TYPE IN CLASS: the lines of given/typed/2-still-reserved.py
        order.status, order.reason = status, reason  # sent_at stays NULL, so the relay will send the event
        if status == "CANCELLED":
            product = await db.get(Product, order.product_id, with_for_update=True,
                                   options=[selectinload(Product.category)])
            product.stock += order.quantity
            await cache.save(product.id, product_mapper.to_dict(product))
    log.info("Order %s is %s", order_id, status)
