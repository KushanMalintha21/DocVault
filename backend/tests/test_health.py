from collections.abc import AsyncIterator

from httpx import AsyncClient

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


async def test_liveness(client: AsyncClient) -> None:
    resp = await client.get("/health/live")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


async def test_readiness_ok(client: AsyncClient) -> None:
    _override(fail=False)
    resp = await client.get("/health/ready")
    assert resp.status_code == 200


async def test_readiness_db_down(client: AsyncClient) -> None:
    _override(fail=True)
    resp = await client.get("/health/ready")
    assert resp.status_code == 503
    assert resp.headers["content-type"].startswith("application/problem+json")


async def test_health_needs_no_authentication(client: AsyncClient) -> None:
    resp = await client.get("/health/live")
    assert resp.status_code == 200
