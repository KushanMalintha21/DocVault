from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import Base
from app.db.session import get_engine, get_session


def test_engine_is_created_once() -> None:
    assert get_engine() is get_engine()


async def test_get_session_yields_an_async_session() -> None:
    # Creating a session does not connect, so no database is needed here.
    gen = get_session()
    session = await anext(gen)
    assert isinstance(session, AsyncSession)
    await gen.aclose()


def test_base_has_metadata() -> None:
    assert Base.metadata is not None
