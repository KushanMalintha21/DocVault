from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

from app.db.session import get_session
from app.main import app


class _FakeSession:
    def __init__(self, fail: bool) -> None:
        self.fail = fail

    async def execute(self, *_: object) -> None:
        if self.fail:
            raise ConnectionError("db down")


def _override(fail: bool) -> None:
    async def fake() -> AsyncIterator[_FakeSession]:
        yield _FakeSession(fail)

    app.dependency_overrides[get_session] = fake


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    app.dependency_overrides.clear()


async def test_liveness(client: AsyncClient) -> None:
    resp = await client.get("/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


async def test_readiness_ok(client: AsyncClient) -> None:
    _override(fail=False)
    resp = await client.get("/readyz")
    assert resp.status_code == 200


async def test_readiness_db_down(client: AsyncClient) -> None:
    _override(fail=True)
    resp = await client.get("/readyz")
    assert resp.status_code == 503
