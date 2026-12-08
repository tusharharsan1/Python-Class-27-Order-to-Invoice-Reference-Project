import asyncio
import logging

from aiokafka import AIOKafkaProducer
from aiokafka.admin import AIOKafkaAdminClient, NewTopic

from app.core.config import settings

log = logging.getLogger("uvicorn.error")  # so the line shows in USERS


async def make_topic(name: str) -> None:
    """Makes the topic when the service starts. A topic that is already there stays as it is."""
    admin = AIOKafkaAdminClient(bootstrap_servers=settings.kafka_servers)
    try:
        await admin.start()
        # 3 partitions: up to 3 readers of one team can work side by side. 1 copy: we have only one broker.
        await admin.create_topics([NewTopic(name, num_partitions=3, replication_factor=1)])
    finally:
        await admin.close()


async def make_producer() -> AIOKafkaProducer:
    """One producer for the whole service. It writes to Kafka."""
    producer = AIOKafkaProducer(
        bootstrap_servers=settings.kafka_servers,
        acks="all",                # wait for every in-sync copy. The library's own default is 1
        enable_idempotence=True,   # the broker drops a second copy of the same message. The default is off
        key_serializer=str.encode,    # Kafka keeps bytes, so text becomes bytes here
        value_serializer=str.encode,
        retry_backoff_ms=1000,     # when Kafka is down, try again once a second
    )
    await producer.start()
    return producer


async def stop_producer(producer: AIOKafkaProducer) -> None:
    """Sends what is still waiting in memory, but it does not wait for ever."""
    try:
        await asyncio.wait_for(producer.stop(), timeout=5)
    except TimeoutError:
        log.warning("Kafka did not answer for 5 seconds. The messages that were still waiting are lost")
