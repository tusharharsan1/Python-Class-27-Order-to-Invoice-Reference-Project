from datetime import UTC, datetime
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class UserRegistered(BaseModel):
    """The fact "a user signed up", as other services will read it. Only what they need: never the password hash."""
    event_id: UUID = Field(default_factory=uuid4)  # with this id a reader can spot the same event twice
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    user_id: int
    email: str
