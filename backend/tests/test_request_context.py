from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.core.request_context import (
    RequestIdMiddleware,
    get_client_ip,
    get_request_id,
    get_user_agent,
)


def _app() -> FastAPI:
    app = FastAPI()
    app.add_middleware(RequestIdMiddleware)

    @app.get("/ctx")
    async def ctx() -> dict[str, str | None]:
        return {"rid": get_request_id(), "ip": get_client_ip(), "ua": get_user_agent()}

    return app


async def test_middleware_captures_ip_user_agent_and_request_id() -> None:
    transport = ASGITransport(app=_app(), client=("198.51.100.7", 1234))
    async with AsyncClient(transport=transport, base_url="http://t") as client:
        resp = await client.get("/ctx", headers={"User-Agent": "agent/1", "X-Request-ID": "abc"})
    assert resp.json() == {"rid": "abc", "ip": "198.51.100.7", "ua": "agent/1"}


async def test_invalid_request_id_is_replaced_and_context_does_not_leak() -> None:
    transport = ASGITransport(app=_app(), client=("not-an-ip", 1))
    async with AsyncClient(transport=transport, base_url="http://t") as client:
        resp = await client.get("/ctx", headers={"X-Request-ID": "x" * 200})
    body = resp.json()
    assert body["rid"] != "x" * 200
    assert body["ip"] is None  # an unparsable peer address is dropped, not stored
    assert get_request_id() == "-"  # reset after the request
