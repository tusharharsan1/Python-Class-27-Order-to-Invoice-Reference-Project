import logging
from asyncio import Future

from aiokafka import AIOKafkaProducer

from app.db.models import User
from app.events import UserRegistered

log = logging.getLogger("uvicorn.error")  # so the line shows in USERS


class UserEventPublisher:
    """Tells the other services what happened to a user. It does not know who reads it."""

    def __init__(self, producer: AIOKafkaProducer):
        self.producer = producer

    async def user_registered(self, user: User) -> None:
        event = UserRegistered(user_id=user.id, email=user.email)
        # The key is the user id: all events of one user go to one partition, in order.
        answer = await self.producer.send("user.registered", key=str(user.id), value=event.model_dump_json())
        answer.add_done_callback(self.write_answer)  # the signup does not wait for the answer of Kafka

    @staticmethod
    def write_answer(answer: Future) -> None:
        """Runs when Kafka has answered: with an error, or with the place where the message landed."""
        if answer.cancelled():
            log.warning("The service stopped before Kafka took the message")
        elif answer.exception():
            log.warning("Could not send user.registered: %s", answer.exception())
        else:
            log.info("Sent user.registered to partition %s at offset %s", answer.result().partition, answer.result().offset)
