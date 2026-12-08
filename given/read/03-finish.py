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
