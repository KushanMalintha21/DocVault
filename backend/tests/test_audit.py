"""Audit writer (FR-AUD-001, FR-AUD-002)."""

import uuid
from collections.abc import Awaitable, Callable

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import request_context
from app.models.audit_event import AuditEvent, Outcome
from app.models.user import User
from app.services import audit

MakeUser = Callable[..., Awaitable[User]]


async def test_records_the_actor_target_and_request_context(
    db_session: AsyncSession, make_user: MakeUser
) -> None:
    actor = await make_user()
    request_context._request_id.set("req-42")
    request_context._client_ip.set("203.0.113.9")
    request_context._user_agent.set("pytest-agent")
    target = uuid.uuid4()

    event = await audit.record(
        db_session,
        action="document.download",
        actor=actor,
        target_type="document",
        target_id=target,
        details={"version": 3},
    )

    row = (
        await db_session.execute(select(AuditEvent).where(AuditEvent.id == event.id))
    ).scalar_one()
    assert row.action == "document.download"
    assert row.outcome == "success"
    assert row.actor_id == actor.id
    assert row.actor_email == actor.email
    assert row.target_type == "document"
    assert row.target_id == str(target)
    assert str(row.ip) == "203.0.113.9"
    assert row.user_agent == "pytest-agent"
    assert row.request_id == "req-42"
    assert row.details == {"version": 3}
    assert row.occurred_at is not None


async def test_system_and_denied_events_have_no_actor(db_session: AsyncSession) -> None:
    event = await audit.record(db_session, action="auth.denied", outcome=Outcome.DENIED)
    assert event.actor_id is None
    assert event.actor_email is None
    assert event.outcome == "denied"
    assert event.details == {}


@pytest.mark.parametrize("key", ["token", "Password", "AUTHORIZATION", "refresh_token"])
async def test_secrets_are_refused_in_details(db_session: AsyncSession, key: str) -> None:
    with pytest.raises(ValueError, match="secrets"):
        await audit.record(db_session, action="x", details={key: "value"})


async def test_an_unknown_outcome_is_rejected_by_the_database(db_session: AsyncSession) -> None:
    from sqlalchemy.exc import IntegrityError

    event = AuditEvent(action="x", outcome="maybe", request_id="r")
    db_session.add(event)
    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_the_event_rolls_back_with_the_change_it_describes(db_session: AsyncSession) -> None:
    marker = f"rollback-{uuid.uuid4().hex}"
    savepoint = await db_session.begin_nested()
    await audit.record(db_session, action=marker)
    await savepoint.rollback()
    count = await db_session.scalar(
        select(func.count()).select_from(AuditEvent).where(AuditEvent.action == marker)
    )
    assert count == 0
