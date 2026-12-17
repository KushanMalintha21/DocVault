import asyncio
import os
import subprocess
import sys
import time
import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path
from typing import Any

import asyncpg
import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from httpx import ASGITransport, AsyncClient
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

# Tests always run against their own database, never the development one. This must be set
# before the app is imported so that settings and Alembic pick it up.
TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+asyncpg://docvault:docvault_local_only@localhost:5432/docvault_test",
)
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
# Migrations run as the owner role, like in production, against the test database.
os.environ["MIGRATION_DATABASE_URL"] = TEST_DATABASE_URL
# A blank value (unset in Compose) falls back to the local default.
APP_DB_PASSWORD = os.environ.get("APP_DB_PASSWORD") or "docvault_app_local_only"
os.environ["APP_DB_PASSWORD"] = APP_DB_PASSWORD
os.environ["ENVIRONMENT"] = "test"
os.environ["COGNITO_USER_POOL_ID"] = "ap-south-1_TESTPOOL"
os.environ["COGNITO_APP_CLIENT_ID"] = "test-client-id"

from app.api.deps import get_identity_provider, get_token_verifier  # noqa: E402
from app.core.security import TokenVerifier  # noqa: E402
from app.db.bootstrap import app_role_name, bootstrap  # noqa: E402
from app.db.session import get_session  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import User, UserRole  # noqa: E402
from tests.fakes import FakeIdentityProvider  # noqa: E402

ISSUER = "https://cognito-idp.ap-south-1.amazonaws.com/ap-south-1_TESTPOOL"
CLIENT_ID = "test-client-id"
BACKEND_DIR = Path(__file__).resolve().parent.parent


async def _create_database_and_reset_schema() -> None:
    url = make_url(TEST_DATABASE_URL)
    dsn = dict(user=url.username, password=url.password, host=url.host, port=url.port or 5432)
    last_error: Exception | None = None
    for _ in range(30):  # the database container may still be starting
        try:
            admin = await asyncpg.connect(database="postgres", **dsn)
            break
        except OSError as exc:
            last_error = exc
            await asyncio.sleep(1)
    else:
        raise RuntimeError(f"PostgreSQL is not reachable for tests: {last_error}")
    try:
        exists = await admin.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", url.database)
        if not exists:
            await admin.execute(f'CREATE DATABASE "{url.database}"')
    finally:
        await admin.close()
    conn = await asyncpg.connect(database=url.database, **dsn)
    try:
        await conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
        await conn.execute("DROP TYPE IF EXISTS user_role")
    finally:
        await conn.close()


@pytest.fixture(scope="session", autouse=True)
def _migrated_database() -> None:
    """Fresh schema built by the real migrations, so tests also prove the migrations work."""
    asyncio.run(_create_database_and_reset_schema())
    # The restricted application role exists before the migrations run, as in Compose.
    asyncio.run(bootstrap(TEST_DATABASE_URL, APP_DB_PASSWORD))
    subprocess.run(  # noqa: S603
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_DIR,
        check=True,
    )


@pytest.fixture
async def app_role_engine() -> AsyncIterator[AsyncEngine]:
    """An engine connected as the restricted application role (the one the API uses)."""
    url = make_url(TEST_DATABASE_URL).set(username=app_role_name(), password=APP_DB_PASSWORD)
    engine = create_async_engine(url, poolclass=NullPool)
    yield engine
    await engine.dispose()


@pytest.fixture
async def db_session() -> AsyncIterator[AsyncSession]:
    """A session whose changes are rolled back after each test."""
    engine = create_async_engine(TEST_DATABASE_URL, poolclass=NullPool)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        session = AsyncSession(
            bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False
        )
        try:
            yield session
        finally:
            await session.close()
            await transaction.rollback()
    await engine.dispose()


# --- Cognito stand-in: tokens signed with a test key and a stubbed key lookup ---------------

_private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
_other_private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)


async def _resolve_test_key(_token: str) -> Any:
    return _private_key.public_key()


@pytest.fixture
def make_token() -> Callable[..., str]:
    def _make(sub: str, **overrides: Any) -> str:
        now = int(time.time())
        claims: dict[str, Any] = {
            "sub": sub,
            "iss": ISSUER,
            "client_id": CLIENT_ID,
            "token_use": "access",  # noqa: S105
            "iat": now,
            "exp": now + 600,
        }
        signing_key = overrides.pop("signing_key", _private_key)
        claims.update(overrides)
        claims = {k: v for k, v in claims.items() if v is not None}
        return jwt.encode(claims, signing_key, algorithm="RS256", headers={"kid": "test-key"})

    return _make


@pytest.fixture
def other_signing_key() -> Any:
    return _other_private_key


@pytest.fixture
async def make_user(db_session: AsyncSession) -> Callable[..., Awaitable[User]]:
    async def _make(
        role: UserRole = UserRole.MEMBER, is_active: bool = True, sub: str | None = None
    ) -> User:
        unique = uuid.uuid4().hex[:8]
        user = User(
            cognito_sub=sub or f"sub-{unique}",
            email=f"user-{unique}@example.com",
            display_name=f"User {unique}",
            role=role,
            is_active=is_active,
        )
        db_session.add(user)
        await db_session.flush()
        return user

    return _make


@pytest.fixture
def fake_idp() -> FakeIdentityProvider:
    return FakeIdentityProvider()


@pytest.fixture
async def client(
    db_session: AsyncSession, fake_idp: FakeIdentityProvider
) -> AsyncIterator[AsyncClient]:
    async def _session_override() -> AsyncIterator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_session] = _session_override
    app.dependency_overrides[get_token_verifier] = lambda: TokenVerifier(
        ISSUER, CLIENT_ID, _resolve_test_key
    )
    app.dependency_overrides[get_identity_provider] = lambda: fake_idp
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()
