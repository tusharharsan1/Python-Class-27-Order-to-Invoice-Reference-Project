async def send_finished_orders(producer: AIOKafkaProducer) -> int:
    """The relay: the order row is the outbox. Up to 10 finished orders that are not sent yet."""
    async with SessionLocal() as db, db.begin():
        orders = (await db.scalars(
            select(Order).where(Order.status != "RESERVED", Order.sent_at.is_(None))
            .order_by(Order.created_at).limit(10).with_for_update(skip_locked=True))).all()
        for order in orders:
            await producer.send_and_wait("orders", key=str(order.id).encode(), value=event_of(order))
            order.sent_at = utc_now()
    return len(orders)
