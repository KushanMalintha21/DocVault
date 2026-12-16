"""Per-request context: request ID (API_DESIGN.md) plus client IP and user agent for auditing."""

import ipaddress
import uuid
from contextvars import ContextVar

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import Response

_request_id: ContextVar[str] = ContextVar("request_id", default="-")
_client_ip: ContextVar[str | None] = ContextVar("client_ip", default=None)
_user_agent: ContextVar[str | None] = ContextVar("user_agent", default=None)

_MAX_USER_AGENT = 512


def get_request_id() -> str:
    return _request_id.get()


def get_client_ip() -> str | None:
    return _client_ip.get()


def get_user_agent() -> str | None:
    return _user_agent.get()


def _valid_ip(value: str | None) -> str | None:
    if not value:
        return None
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        return None


class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        incoming = request.headers.get("X-Request-ID", "")
        # Only accept a sane client value; otherwise generate one.
        rid = incoming if 0 < len(incoming) <= 64 and incoming.isascii() else str(uuid.uuid4())
        # The peer address. Behind the ALB this is the load balancer; reading the real client
        # from X-Forwarded-For safely is done with the deployment work (see backend README).
        ip = _valid_ip(request.client.host if request.client else None)
        agent = request.headers.get("User-Agent") or None
        tokens = (
            _request_id.set(rid),
            _client_ip.set(ip),
            _user_agent.set(agent[:_MAX_USER_AGENT] if agent else None),
        )
        try:
            response = await call_next(request)
        finally:
            _request_id.reset(tokens[0])
            _client_ip.reset(tokens[1])
            _user_agent.reset(tokens[2])
        response.headers["X-Request-ID"] = rid
        return response
