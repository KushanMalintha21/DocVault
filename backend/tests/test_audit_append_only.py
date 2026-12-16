"""FR-AUD-003: the application role cannot update, delete or truncate audit events."""

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError, ProgrammingError
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession


async def _insert(engine: AsyncEngine, action: str) -> int:
    async with engine.begin() as conn:
        result = await conn.execute(
            text(
                "INSERT INTO audit_events (action, outcome, request_id) "
                "VALUES (:a, 'success', 'r') RETURNING id"
            ),
            {"a": action},
        )
        return int(result.scalar_one())


async def test_application_role_can_insert_and_select(app_role_engine: AsyncEngine) -> None:
    action = f"append-{uuid.uuid4().hex}"
    event_id = await _insert(app_role_engine, action)
    async with app_role_engine.connect() as conn:
        found = await conn.scalar(
            text("SELECT action FROM audit_events WHERE id = :i"), {"i": event_id}
        )
    assert found == action


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE audit_events SET action = 'tampered' WHERE id = :i",
        "DELETE FROM audit_events WHERE id = :i",
        "TRUNCATE audit_events",
    ],
)
async def test_application_role_cannot_change_or_remove_events(
    app_role_engine: AsyncEngine, statement: str
) -> None:
    event_id = await _insert(app_role_engine, f"keep-{uuid.uuid4().hex}")
    with pytest.raises(ProgrammingError, match="permission denied"):
        async with app_role_engine.begin() as conn:
            await conn.execute(text(statement), {"i": event_id} if ":i" in statement else {})


@pytest.mark.parametrize(
    "statement",
    [
        "UPDATE audit_events SET action = 'tampered'",
        "DELETE FROM audit_events",
        "TRUNCATE audit_events",
    ],
)
async def test_even_the_owner_is_stopped_by_the_trigger(
    db_session: AsyncSession, statement: str
) -> None:
    await db_session.execute(
        text("INSERT INTO audit_events (action, outcome, request_id) VALUES ('x', 'success', 'r')")
    )
    with pytest.raises(DBAPIError, match="append-only"):
        await db_session.execute(text(statement))


async def test_application_role_can_still_manage_ordinary_tables(
    app_role_engine: AsyncEngine,
) -> None:
    # Deactivating a user (FR-AUTH-005) must keep working with the restricted role.
    async with app_role_engine.begin() as conn:
        await conn.execute(text("UPDATE users SET is_active = is_active WHERE false"))
