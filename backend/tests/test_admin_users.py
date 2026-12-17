"""Admin user management: permission matrix, invitation, listing, changes (FR-AUTH-002, -005)."""

import uuid
from collections.abc import Awaitable, Callable
from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api import deps
from app.api.deps import get_identity_provider
from app.main import app
from app.models.audit_event import AuditEvent
from app.models.user import User, UserRole
from tests.fakes import FakeIdentityProvider

MakeToken = Callable[..., str]
MakeUser = Callable[..., Awaitable[User]]
BASE = "/api/v1/admin/users"
INVITE = {"email": "new.person@example.com", "display_name": "New Person", "role": "member"}


def _auth(user: User, make_token: MakeToken) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(user.cognito_sub)}"}


async def _events(session: AsyncSession, action: str) -> list[AuditEvent]:
    rows = await session.scalars(
        select(AuditEvent).where(AuditEvent.action == action).order_by(AuditEvent.id)
    )
    return list(rows.all())


# --- permission matrix (docs/TESTING.md section 3) -------------------------------------------


def _requests(target: uuid.UUID) -> list[tuple[str, str, dict[str, Any] | None]]:
    return [
        ("POST", BASE, INVITE),
        ("GET", BASE, None),
        ("PATCH", f"{BASE}/{target}", {"display_name": "Renamed"}),
    ]


@pytest.mark.parametrize("index", [0, 1, 2])
async def test_unauthenticated_is_401(client: AsyncClient, index: int) -> None:
    method, url, body = _requests(uuid.uuid4())[index]
    resp = await client.request(method, url, json=body)
    assert resp.status_code == 401


@pytest.mark.parametrize("index", [0, 1, 2])
async def test_inactive_admin_is_401(
    client: AsyncClient, make_user: MakeUser, make_token: MakeToken, index: int
) -> None:
    admin = await make_user(role=UserRole.ADMIN, is_active=False)
    method, url, body = _requests(uuid.uuid4())[index]
    resp = await client.request(method, url, json=body, headers=_auth(admin, make_token))
    assert resp.status_code == 401


@pytest.mark.parametrize("role", [UserRole.MEMBER, UserRole.VIEWER])
@pytest.mark.parametrize("index", [0, 1, 2])
async def test_non_admins_are_forbidden_and_the_denial_is_audited(
    client: AsyncClient,
    db_session: AsyncSession,
    fake_idp: FakeIdentityProvider,
    make_user: MakeUser,
    make_token: MakeToken,
    role: UserRole,
    index: int,
) -> None:
    actor = await make_user(role=role)
    target = await make_user()
    method, url, body = _requests(target.id)[index]
    before = target.display_name
    resp = await client.request(method, url, json=body, headers=_auth(actor, make_token))
    assert resp.status_code == 403
    assert resp.headers["content-type"].startswith("application/problem+json")
    assert fake_idp.calls == []  # nothing reached the identity provider
    await db_session.refresh(target)
    assert target.display_name == before
    denied = [
        e
        for e in await db_session.scalars(
            select(AuditEvent).where(
                AuditEvent.outcome == "denied", AuditEvent.actor_id == actor.id
            )
        )
    ]
    assert len(denied) == 1 and denied[0].action in {"user.invite", "user.list", "user.update"}


async def test_admin_is_allowed_everywhere(
    client: AsyncClient, make_user: MakeUser, make_token: MakeToken
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    target = await make_user()
    headers = _auth(admin, make_token)
    assert (await client.post(BASE, json=INVITE, headers=headers)).status_code == 201
    assert (await client.get(BASE, headers=headers)).status_code == 200
    resp = await client.patch(f"{BASE}/{target.id}", json={"role": "viewer"}, headers=headers)
    assert resp.status_code == 200


# --- invitation ------------------------------------------------------------------------------


async def test_invite_creates_the_account_the_user_and_an_audit_event(
    client: AsyncClient,
    db_session: AsyncSession,
    fake_idp: FakeIdentityProvider,
    make_user: MakeUser,
    make_token: MakeToken,
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    resp = await client.post(
        BASE,
        json={"email": "New.Person@Example.COM", "display_name": " New Person ", "role": "viewer"},
        headers=_auth(admin, make_token),
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["email"] == "new.person@example.com"
    assert body["display_name"] == "New Person"
    assert body["role"] == "viewer"
    assert body["is_active"] is True
    assert body["last_login_at"] is None

    stored = await db_session.get(User, uuid.UUID(body["id"]))
    assert stored is not None
    assert stored.cognito_sub == fake_idp.accounts["new.person@example.com"]["sub"]

    [event] = await _events(db_session, "user.invite")
    assert event.outcome == "success"
    assert event.actor_id == admin.id
    assert event.target_id == body["id"]
    assert event.details == {
        "email": "new.person@example.com",
        "role": "viewer",
        "adopted_existing": False,
    }


async def test_invited_user_can_use_the_api_once_they_hold_a_token(
    client: AsyncClient, make_user: MakeUser, make_token: MakeToken, fake_idp: FakeIdentityProvider
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    created = (await client.post(BASE, json=INVITE, headers=_auth(admin, make_token))).json()
    sub = fake_idp.accounts[INVITE["email"]]["sub"]
    me = await client.get("/api/v1/me", headers={"Authorization": f"Bearer {make_token(sub)}"})
    assert me.status_code == 200
    assert me.json()["id"] == created["id"]


async def test_role_defaults_to_member(
    client: AsyncClient, make_user: MakeUser, make_token: MakeToken
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    body = {"email": "x@example.com", "display_name": "X"}
    resp = await client.post(BASE, json=body, headers=_auth(admin, make_token))
    assert resp.json()["role"] == "member"


async def test_duplicate_email_is_409_and_never_reaches_the_provider(
    client: AsyncClient, fake_idp: FakeIdentityProvider, make_user: MakeUser, make_token: MakeToken
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    existing = await make_user()
    body = {**INVITE, "email": existing.email.upper()}
    resp = await client.post(BASE, json=body, headers=_auth(admin, make_token))
    assert resp.status_code == 409
    assert fake_idp.calls == []


async def test_email_already_in_the_provider_but_not_the_database_is_409(
    client: AsyncClient,
    db_session: AsyncSession,
    fake_idp: FakeIdentityProvider,
    make_user: MakeUser,
    make_token: MakeToken,
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    fake_idp.accounts[INVITE["email"]] = {"sub": "orphan", "enabled": True}
    resp = await client.post(BASE, json=INVITE, headers=_auth(admin, make_token))
    assert resp.status_code == 409
    assert await db_session.scalar(select(User).where(User.email == INVITE["email"])) is None
    assert ("delete", INVITE["email"]) not in fake_idp.calls  # an account we did not create


async def test_provider_failure_is_502_and_creates_no_user(
    client: AsyncClient,
    db_session: AsyncSession,
    fake_idp: FakeIdentityProvider,
    make_user: MakeUser,
    make_token: MakeToken,
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    fake_idp.fail_create = True
    resp = await client.post(BASE, json=INVITE, headers=_auth(admin, make_token))
    assert resp.status_code == 502
    assert await db_session.scalar(select(User).where(User.email == INVITE["email"])) is None
    assert await _events(db_session, "user.invite") == []


async def test_a_failed_database_write_removes_the_account_it_just_created(
    client: AsyncClient, fake_idp: FakeIdentityProvider, make_user: MakeUser, make_token: MakeToken
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    taken = await make_user()
    fake_idp.fixed_sub = taken.cognito_sub  # the unique constraint on cognito_sub will fire
    resp = await client.post(BASE, json=INVITE, headers=_auth(admin, make_token))
    assert resp.status_code == 409
    assert ("delete", INVITE["email"]) in fake_idp.calls
    assert INVITE["email"] not in fake_idp.accounts


async def test_a_failed_cleanup_is_survived(
    client: AsyncClient, fake_idp: FakeIdentityProvider, make_user: MakeUser, make_token: MakeToken
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    taken = await make_user()
    fake_idp.fixed_sub = taken.cognito_sub
    fake_idp.fail_delete = True
    resp = await client.post(BASE, json=INVITE, headers=_auth(admin, make_token))
    assert resp.status_code == 409


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({**INVITE, "email": "not-an-email"}, id="bad-email"),
        pytest.param({**INVITE, "display_name": "   "}, id="blank-name"),
        pytest.param({**INVITE, "display_name": "x" * 201}, id="long-name"),
        pytest.param({**INVITE, "role": "superuser"}, id="bad-role"),
        pytest.param({**INVITE, "is_active": False}, id="unexpected-field"),
        pytest.param({"email": INVITE["email"]}, id="missing-name"),
    ],
)
async def test_invite_validation_is_422(
    client: AsyncClient,
    fake_idp: FakeIdentityProvider,
    make_user: MakeUser,
    make_token: MakeToken,
    body: dict[str, Any],
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    resp = await client.post(BASE, json=body, headers=_auth(admin, make_token))
    assert resp.status_code == 422
    assert fake_idp.calls == []


async def test_provisioning_is_refused_when_cognito_is_not_configured(
    client: AsyncClient, make_user: MakeUser, make_token: MakeToken, monkeypatch: pytest.MonkeyPatch
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    app.dependency_overrides.pop(get_identity_provider)
    monkeypatch.setattr(deps, "_build_identity_provider", lambda: None)
    resp = await client.post(BASE, json=INVITE, headers=_auth(admin, make_token))
    assert resp.status_code == 503


# --- listing ---------------------------------------------------------------------------------


async def test_list_returns_every_user_without_secrets(
    client: AsyncClient, make_user: MakeUser, make_token: MakeToken
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    await make_user()
    resp = await client.get(BASE, headers=_auth(admin, make_token))
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["items"]) >= 2
    assert body["next_cursor"] is None or len(body["items"]) == 50
    assert set(body["items"][0]) == {
        "id", "email", "display_name", "role", "is_active", "created_at", "last_login_at",
    }  # fmt: skip


async def test_list_pages_through_every_user_exactly_once(
    client: AsyncClient, make_user: MakeUser, make_token: MakeToken, db_session: AsyncSession
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    for _ in range(4):
        await make_user()
    total = len(list(await db_session.scalars(select(User.id))))
    headers = _auth(admin, make_token)
    seen: list[str] = []
    cursor: str | None = None
    for _ in range(total + 2):
        params: dict[str, Any] = {"limit": 2}
        if cursor:
            params["cursor"] = cursor
        page = (await client.get(BASE, params=params, headers=headers)).json()
        assert len(page["items"]) <= 2
        seen += [u["id"] for u in page["items"]]
        cursor = page["next_cursor"]
        if cursor is None:
            break
    assert len(seen) == total
    assert len(set(seen)) == total


@pytest.mark.parametrize(
    ("params", "status"),
    [
        ({"limit": 0}, 422),
        ({"limit": 201}, 422),
        ({"cursor": "garbage"}, 400),
        ({"unknown": "x"}, 422),
    ],
)
async def test_list_rejects_bad_query_parameters(
    client: AsyncClient,
    make_user: MakeUser,
    make_token: MakeToken,
    params: dict[str, Any],
    status: int,
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    resp = await client.get(BASE, params=params, headers=_auth(admin, make_token))
    assert resp.status_code == status


# --- changes ---------------------------------------------------------------------------------


async def test_role_and_name_changes_are_applied_and_audited(
    client: AsyncClient, db_session: AsyncSession, make_user: MakeUser, make_token: MakeToken
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    target = await make_user(role=UserRole.MEMBER)
    resp = await client.patch(
        f"{BASE}/{target.id}",
        json={"role": "viewer", "display_name": "Renamed"},
        headers=_auth(admin, make_token),
    )
    assert resp.status_code == 200
    assert resp.json()["role"] == "viewer"
    assert resp.json()["display_name"] == "Renamed"
    [event] = await _events(db_session, "user.update")
    assert event.outcome == "success"
    assert event.actor_id == admin.id
    assert event.target_id == str(target.id)
    assert event.details["changes"]["role"] == {"from": "member", "to": "viewer"}
    assert event.details["changes"]["display_name"]["to"] == "Renamed"


async def test_deactivation_takes_effect_on_the_next_call_and_disables_sign_in(
    client: AsyncClient, fake_idp: FakeIdentityProvider, make_user: MakeUser, make_token: MakeToken
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    target = await make_user()
    fake_idp.accounts[target.email] = {"sub": target.cognito_sub, "enabled": True}
    token = {"Authorization": f"Bearer {make_token(target.cognito_sub)}"}
    assert (await client.get("/api/v1/me", headers=token)).status_code == 200

    resp = await client.patch(
        f"{BASE}/{target.id}", json={"is_active": False}, headers=_auth(admin, make_token)
    )
    assert resp.status_code == 200
    assert resp.json()["is_active"] is False
    assert fake_idp.accounts[target.email]["enabled"] is False
    assert (await client.get("/api/v1/me", headers=token)).status_code == 401  # FR-AUTH-005


async def test_deactivation_stands_when_the_provider_is_down(
    client: AsyncClient,
    db_session: AsyncSession,
    fake_idp: FakeIdentityProvider,
    make_user: MakeUser,
    make_token: MakeToken,
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    target = await make_user()
    fake_idp.fail_disable = True
    resp = await client.patch(
        f"{BASE}/{target.id}", json={"is_active": False}, headers=_auth(admin, make_token)
    )
    assert resp.status_code == 200
    token = {"Authorization": f"Bearer {make_token(target.cognito_sub)}"}
    assert (await client.get("/api/v1/me", headers=token)).status_code == 401
    outcomes = [e.outcome for e in await _events(db_session, "user.update")]
    assert outcomes == ["success", "error"]


async def test_reactivation_enables_the_provider_account_first(
    client: AsyncClient, fake_idp: FakeIdentityProvider, make_user: MakeUser, make_token: MakeToken
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    target = await make_user(is_active=False)
    fake_idp.accounts[target.email] = {"sub": target.cognito_sub, "enabled": False}
    resp = await client.patch(
        f"{BASE}/{target.id}", json={"is_active": True}, headers=_auth(admin, make_token)
    )
    assert resp.status_code == 200
    assert resp.json()["is_active"] is True
    assert fake_idp.accounts[target.email]["enabled"] is True


async def test_reactivation_changes_nothing_when_the_provider_refuses(
    client: AsyncClient,
    db_session: AsyncSession,
    fake_idp: FakeIdentityProvider,
    make_user: MakeUser,
    make_token: MakeToken,
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    target = await make_user(is_active=False)
    fake_idp.fail_enable = True
    resp = await client.patch(
        f"{BASE}/{target.id}", json={"is_active": True}, headers=_auth(admin, make_token)
    )
    assert resp.status_code == 502
    await db_session.refresh(target)
    assert target.is_active is False


@pytest.mark.parametrize("change", [{"is_active": False}, {"role": "member"}, {"role": "viewer"}])
async def test_an_admin_cannot_lock_themselves_out(
    client: AsyncClient,
    db_session: AsyncSession,
    fake_idp: FakeIdentityProvider,
    make_user: MakeUser,
    make_token: MakeToken,
    change: dict[str, Any],
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    resp = await client.patch(f"{BASE}/{admin.id}", json=change, headers=_auth(admin, make_token))
    assert resp.status_code == 409
    await db_session.refresh(admin)
    assert admin.is_active is True and admin.role is UserRole.ADMIN
    assert fake_idp.calls == []
    [event] = await _events(db_session, "user.update")
    assert event.outcome == "denied"


async def test_an_admin_may_change_their_own_name(
    client: AsyncClient, make_user: MakeUser, make_token: MakeToken
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    resp = await client.patch(
        f"{BASE}/{admin.id}", json={"display_name": "Me", "role": "admin"},
        headers=_auth(admin, make_token),
    )  # fmt: skip
    assert resp.status_code == 200
    assert resp.json()["display_name"] == "Me"


async def test_a_change_that_changes_nothing_writes_no_event(
    client: AsyncClient, db_session: AsyncSession, make_user: MakeUser, make_token: MakeToken
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    target = await make_user(role=UserRole.MEMBER)
    resp = await client.patch(
        f"{BASE}/{target.id}", json={"role": "member"}, headers=_auth(admin, make_token)
    )
    assert resp.status_code == 200
    assert await _events(db_session, "user.update") == []


async def test_unknown_user_is_404(
    client: AsyncClient, make_user: MakeUser, make_token: MakeToken
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    resp = await client.patch(
        f"{BASE}/{uuid.uuid4()}", json={"role": "viewer"}, headers=_auth(admin, make_token)
    )
    assert resp.status_code == 404


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"role": "root"},
        {"is_active": "maybe"},
        {"email": "x@example.com"},
        {"display_name": ""},
    ],
)
async def test_update_validation_is_422(
    client: AsyncClient, make_user: MakeUser, make_token: MakeToken, body: dict[str, Any]
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    target = await make_user()
    resp = await client.patch(f"{BASE}/{target.id}", json=body, headers=_auth(admin, make_token))
    assert resp.status_code == 422


async def test_malformed_user_id_is_422(
    client: AsyncClient, make_user: MakeUser, make_token: MakeToken
) -> None:
    admin = await make_user(role=UserRole.ADMIN)
    resp = await client.patch(
        f"{BASE}/not-a-uuid", json={"role": "viewer"}, headers=_auth(admin, make_token)
    )
    assert resp.status_code == 422
