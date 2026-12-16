from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


async def get_by_cognito_sub(session: AsyncSession, sub: str) -> User | None:
    result = await session.execute(select(User).where(User.cognito_sub == sub))
    return result.scalar_one_or_none()
