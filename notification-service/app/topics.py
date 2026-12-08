from aiokafka.admin import AIOKafkaAdminClient, NewTopic

from app.config import settings


async def make_topic(name: str) -> None:
    """Makes the topic if it is not there yet, with 3 partitions, like user.registered."""
    admin = AIOKafkaAdminClient(bootstrap_servers=settings.kafka_servers)
    try:
        await admin.start()
        await admin.create_topics([NewTopic(name, num_partitions=3, replication_factor=1)])
    finally:
        await admin.close()
