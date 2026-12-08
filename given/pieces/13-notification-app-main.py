import asyncio
import logging

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from pydantic import ValidationError
from redis.asyncio import from_url

from app.config import settings
from app.events import OrderFinished, UserRegistered
from app.mailer import send_mail
from app.topics import make_topic

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
logging.getLogger("aiokafka").setLevel(logging.WARNING)
log = logging.getLogger("notification-service")

TEXT = "Hi, your ShopNest account is ready. Happy shopping!"
DEAD_LETTERS = "user.registered-dlt"  # a normal topic, for the messages that keep failing
WEEK = 7 * 24 * 60 * 60               # seconds
redis = from_url(settings.redis_url)


async def handle(message) -> None:
    """The work for one message: read the event, send the welcome email."""
    if message.topic == "orders":
        return await handle_order(message)
    event = UserRegistered.model_validate_json(message.value)
    log.info("Read the event of user %s from partition %s at offset %s", event.user_id, message.partition, message.offset)
    await redis.hset("customer-email", str(event.user_id), event.email)  # our own small copy, for the order emails

    # Claim this event, like the lock in the Redis class: only the first claim gets an answer.
    done_key = f"welcome:{event.event_id}"
    first = await redis.set(done_key, "sent", nx=True, ex=WEEK)
    if not first:
        log.info("Already sent for event %s. Skipping.", event.event_id)
        return

    try:
        await asyncio.to_thread(send_mail, event.email, "Welcome to ShopNest", TEXT)
    except Exception:
        await redis.delete(done_key)  # the email did not go: give the claim back, so the next try can send it
        raise
    log.info("Welcome email sent to %s", event.email)


def order_mail(event: OrderFinished) -> tuple[str, str]:
    """The subject and the text of the email for one finished order."""
    item = f"{event.quantity} x {event.title}"
    if event.type == "order.confirmed":
        return "Your ShopNest invoice", (f"Hi, thank you for your order.\n\nOrder: {event.order_id}\nItem: {item}\n"
                                         f"Paid: Rs {event.amount / 100:.2f}\n\nWe will write again when it ships.")
    known = (event.reason or "").startswith("Payment ")  # the payment service itself said: never paid
    after = ("No money was taken for this order." if known else
             "If money left your account for this order, reply to this email and we will sort it out.")
    return "Your ShopNest order is cancelled", (f"Hi, your order {event.order_id} for {item} is cancelled: {event.reason}."
                                                f"\n\nWe released the items we were holding for you. {after} "
                                                "You can order again at any time.")


async def handle_order(message) -> None:
    """An order is confirmed or cancelled: send the invoice or the cancel email, once."""
    event = OrderFinished.model_validate_json(message.value)
    email = await redis.hget("customer-email", event.user_id)
    if email is None:
        raise LookupError(f"We have no email for user {event.user_id}")  # three tries, then the dead-letter topic
    done_key = f"order-mail:{event.event_id}"
    if not await redis.set(done_key, "sent", nx=True, ex=WEEK):
        log.info("Already sent for event %s. Skipping.", event.event_id)
        return
    subject, text = order_mail(event)
    try:
        await asyncio.to_thread(send_mail, email.decode(), subject, text)
    except Exception:
        await redis.delete(done_key)
        raise
    log.info("%s sent to %s for order %s", subject, email.decode(), event.order_id)


async def handle_or_move(message, producer: AIOKafkaProducer) -> None:
    """Three tries, one second apart. A message that still fails goes to the dead-letter topic, and we go on."""
    for attempt in (1, 2, 3):
        try:
            return await handle(message)
        except ValidationError as error:   # a broken message: another try cannot repair it
            problem = error
            break
        except Exception as error:         # the mail server may be down for a moment, so try again
            problem = error
            log.warning("Try %s of 3 failed: %s", attempt, error)
            await asyncio.sleep(1)

    await producer.send_and_wait(
        DEAD_LETTERS,
        key=message.key,
        value=message.value,               # the original bytes, not one letter changed
        partition=message.partition,
        headers=[("original-topic", message.topic.encode()), ("error", type(problem).__name__.encode())],
    )
    log.error("Moved partition %s offset %s to %s: %s", message.partition, message.offset, DEAD_LETTERS, type(problem).__name__)


async def main() -> None:
    await make_topic(DEAD_LETTERS)
    await make_topic("orders")
    producer = AIOKafkaProducer(bootstrap_servers=settings.kafka_servers, acks="all", enable_idempotence=True)
    await producer.start()
    consumer = AIOKafkaConsumer(
        "user.registered", "orders",
        bootstrap_servers=settings.kafka_servers,
        group_id="notification-service",  # the name of our team
        auto_offset_reset="earliest",     # a new team starts at the oldest message, not only at new ones
        enable_auto_commit=False,         # we save the bookmark ourselves, after the work
    )
    await consumer.start()
    log.info("Waiting for messages")
    try:
        async for message in consumer:
            await handle_or_move(message, producer)
            await consumer.commit()       # the bookmark: the work for this message is done
    finally:
        await consumer.stop()
        await producer.stop()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info("Stopped")
