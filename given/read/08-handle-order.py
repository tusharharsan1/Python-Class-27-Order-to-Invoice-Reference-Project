async def handle_order(message) -> None:
    """An order is confirmed or cancelled: send the invoice or the cancel email, once."""
    event = OrderFinished.model_validate_json(message.value)
    done_key = f"order-mail:{event.event_id}"
    if not await redis.set(done_key, "sent", nx=True, ex=WEEK):
        log.info("Already sent for event %s. Skipping.", event.event_id)
        return
    subject, text = order_mail(event)
    try:
        await asyncio.to_thread(send_mail, event.email, subject, text)
    except Exception:
        await redis.delete(done_key)
        raise
    log.info("%s sent to %s for order %s", subject, event.email, event.order_id)
