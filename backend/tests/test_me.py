"""GET /me: token validation and user mapping (FR-AUTH-004, FR-AUTH-005)."""

from collections.abc import Awaitable, Callable
from typing import Any

import pytest
from httpx import AsyncClient

from app.api.deps import get_token_verifier
from app.main import app
from app.models.user import User, UserRole

MakeToken = Callable[..., str]
MakeUser = Callable[..., Awaitable[User]]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.parametrize("role", list(UserRole))
async def test_me_returns_the_user_for_every_role(
    client: AsyncClient, make_user: MakeUser, make_token: MakeToken, role: UserRole
) -> None:
    user = await make_user(role=role)
    resp = await client.get("/api/v1/me", headers=_auth(make_token(user.cognito_sub)))
    assert resp.status_code == 200
    assert resp.json() == {
        "id": str(user.id),
        "email": user.email,
        "display_name": user.display_name,
        "role": role.value,
    }


async def test_me_without_a_token_is_401_problem_json(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/me", headers={"X-Request-ID": "req-123"})
    assert resp.status_code == 401
    assert resp.headers["content-type"].startswith("application/problem+json")
    assert resp.headers["www-authenticate"] == "Bearer"
    body = resp.json()
    assert body["status"] == 401
    assert body["request_id"] == "req-123"
    assert resp.headers["x-request-id"] == "req-123"


async def test_a_request_id_is_generated_when_none_is_sent(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/me")
    assert resp.json()["request_id"] == resp.headers["x-request-id"]
    assert len(resp.headers["x-request-id"]) > 10


async def test_inactive_user_is_rejected_on_the_next_call(
    client: AsyncClient, make_user: MakeUser, make_token: MakeToken
) -> None:
    user = await make_user(is_active=False)  # FR-AUTH-005
    resp = await client.get("/api/v1/me", headers=_auth(make_token(user.cognito_sub)))
    assert resp.status_code == 401


async def test_unknown_subject_is_rejected(client: AsyncClient, make_token: MakeToken) -> None:
    resp = await client.get("/api/v1/me", headers=_auth(make_token("not-provisioned")))
    assert resp.status_code == 401


@pytest.mark.parametrize(
    "overrides",
    [
        pytest.param({"exp": 1}, id="expired"),
        pytest.param({"iss": "https://evil.example.com/pool"}, id="wrong-issuer"),
        pytest.param({"client_id": "another-client"}, id="wrong-client"),
        pytest.param({"token_use": "id"}, id="id-token-not-access-token"),
        pytest.param({"client_id": None}, id="missing-client-id"),
        pytest.param({"token_use": None}, id="missing-token-use"),
    ],
)
async def test_invalid_tokens_are_rejected(
    client: AsyncClient,
    make_user: MakeUser,
    make_token: MakeToken,
    overrides: dict[str, Any],
) -> None:
    user = await make_user()
    resp = await client.get("/api/v1/me", headers=_auth(make_token(user.cognito_sub, **overrides)))
    assert resp.status_code == 401


async def test_token_signed_with_another_key_is_rejected(
    client: AsyncClient, make_user: MakeUser, make_token: MakeToken, other_signing_key: Any
) -> None:
    user = await make_user()
    token = make_token(user.cognito_sub, signing_key=other_signing_key)
    resp = await client.get("/api/v1/me", headers=_auth(token))
    assert resp.status_code == 401


async def test_unsigned_token_is_rejected(client: AsyncClient, make_user: MakeUser) -> None:
    import base64
    import json

    user = await make_user()

    def b64(data: dict[str, Any]) -> str:
        return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()

    token = f"{b64({'alg': 'none', 'typ': 'JWT'})}.{b64({'sub': user.cognito_sub})}."
    resp = await client.get("/api/v1/me", headers=_auth(token))
    assert resp.status_code == 401


async def test_garbage_token_is_rejected(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/me", headers=_auth("not-a-jwt"))
    assert resp.status_code == 401


async def test_everything_is_rejected_when_cognito_is_not_configured(
    client: AsyncClient, make_user: MakeUser, make_token: MakeToken
) -> None:
    user = await make_user()
    app.dependency_overrides[get_token_verifier] = lambda: None
    resp = await client.get("/api/v1/me", headers=_auth(make_token(user.cognito_sub)))
    assert resp.status_code == 401
