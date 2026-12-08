from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Role, User


class SocialLoginService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def find_or_create(self, provider: str, provider_user_id: str) -> User:
        """Find the person by provider and the provider's id. Never by email. A new person is always a CUSTOMER."""
        result = await self.db.scalars(
            select(User).where(User.provider == provider, User.provider_user_id == provider_user_id)
        )
        user = result.one_or_none()
        if user is None:
            user = User(provider=provider, provider_user_id=provider_user_id, role=Role.CUSTOMER)
            self.db.add(user)
            await self.db.commit()
        return user
