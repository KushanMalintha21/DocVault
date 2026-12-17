"""The first-Admin command: it must work before any Admin exists to invite one."""

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.cli import create_admin
from app.core.errors import Conflict, IdentityProviderError
from app.identity import IdentityProvider
from app.models.audit_event import AuditEvent
from app.models.user import UserRole
from app.services import users as user_service
from tests.fakes import FakeIdentityProvider


async def test_creates_an_active_admin_with_a_system_audit_event(
    db_session: AsyncSession, fake_idp: FakeIdentityProvider
) -> None:
    user = await user_service.bootstrap_admin(
        db_session, fake_idp, email="First.Admin@Example.com", display_name="First Admin"
    )
    assert user.role is UserRole.ADMIN and user.is_active
    assert user.email == "first.admin@example.com"
    assert user.cognito_sub == fake_idp.accounts["first.admin@example.com"]["sub"]
    event = await db_session.scalar(select(AuditEvent).where(AuditEvent.action == "user.invite"))
    assert event is not None and event.actor_id is None
    assert event.details["adopted_existing"] is False


async def test_links_an_account_that_already_exists_in_the_provider(
    db_session: AsyncSession, fake_idp: FakeIdentityProvider
) -> None:
    fake_idp.accounts["me@example.com"] = {"sub": "made-by-hand", "enabled": True}
    user = await user_service.bootstrap_admin(
        db_session, fake_idp, email="me@example.com", display_name="Me"
    )
    assert user.cognito_sub == "made-by-hand"
    event = await db_session.scalar(select(AuditEvent).where(AuditEvent.action == "user.invite"))
    assert event is not None and event.details["adopted_existing"] is True


async def test_refuses_an_email_that_is_already_a_user(
    db_session: AsyncSession, fake_idp: FakeIdentityProvider
) -> None:
    await user_service.bootstrap_admin(
        db_session, fake_idp, email="a@example.com", display_name="A"
    )
    with pytest.raises(Conflict):
        await user_service.bootstrap_admin(
            db_session, fake_idp, email="A@example.com", display_name="A again"
        )


async def test_command_reports_a_missing_pool(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(create_admin, "build_identity_provider", lambda _settings: None)
    assert await create_admin.run("a@example.com", "A") == 2
    assert "COGNITO_USER_POOL_ID" in capsys.readouterr().err


async def test_command_reports_a_provider_failure(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    fake_idp: FakeIdentityProvider,
) -> None:
    fake_idp.fail_create = True
    provider: IdentityProvider = fake_idp
    monkeypatch.setattr(create_admin, "build_identity_provider", lambda _settings: provider)
    assert await create_admin.run("nobody-yet@example.com", "Nobody") == 1
    assert "could not create the user" in capsys.readouterr().err


def test_a_provider_error_is_a_domain_error() -> None:
    assert IdentityProviderError("x").status == 502
