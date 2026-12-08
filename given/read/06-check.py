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
