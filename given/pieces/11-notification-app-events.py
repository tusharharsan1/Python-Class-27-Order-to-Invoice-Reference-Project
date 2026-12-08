from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class UserRegistered(BaseModel):
    """Our own copy of the event. The two services share no code, only the shape of the JSON."""
    event_id: UUID
    occurred_at: datetime
    user_id: int
    email: str


class OrderFinished(BaseModel):
    """The event of the catalog: an order is confirmed or cancelled."""
    event_id: str
    type: str  # order.confirmed or order.cancelled
    order_id: UUID
    user_id: str
    email: str  # the catalog asked the user service for it when Asha ordered
    title: str
    quantity: int
    amount: int  # in paise
    reason: str | None = None
