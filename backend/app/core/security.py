"""Cognito access-token verification (FR-AUTH-004, SECURITY.md section 2).

Validates signature (JWKS), issuer, expiry, ``token_use=access`` and ``client_id`` on every call.
The key lookup is injectable so tests never need the network.
"""

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

import jwt
from jwt import PyJWKClient

from app.core.config import Settings
from app.core.errors import Unauthenticated

KeyResolver = Callable[[str], Awaitable[Any]]
_ACCESS_TOKEN = "access"  # noqa: S105  # a token_use value, not a secret
_REQUIRED_CLAIMS = ["exp", "iss", "sub", "token_use", "client_id"]


class TokenVerifier:
    def __init__(self, issuer: str, client_id: str, key_resolver: KeyResolver) -> None:
        self._issuer = issuer
        self._client_id = client_id
        self._key_resolver = key_resolver

    async def verify(self, token: str) -> dict[str, Any]:
        try:
            key = await self._key_resolver(token)
            claims: dict[str, Any] = jwt.decode(
                token,
                key,
                algorithms=["RS256"],
                issuer=self._issuer,
                options={"require": _REQUIRED_CLAIMS, "verify_aud": False},
            )
        except Exception as exc:  # any failure to validate means unauthenticated
            raise Unauthenticated("Invalid or expired token") from exc
        if claims["token_use"] != _ACCESS_TOKEN or claims["client_id"] != self._client_id:
            raise Unauthenticated("Invalid token")
        return claims


def build_cognito_verifier(settings: Settings) -> TokenVerifier | None:
    """Return a verifier for the configured user pool, or None when Cognito is not configured."""
    if not settings.cognito_user_pool_id or not settings.cognito_app_client_id:
        return None
    issuer = (
        f"https://cognito-idp.{settings.aws_region}.amazonaws.com/{settings.cognito_user_pool_id}"
    )
    jwks = PyJWKClient(f"{issuer}/.well-known/jwks.json", cache_keys=True)

    async def resolve(token: str) -> Any:
        # PyJWKClient does blocking I/O and caches keys; keep it off the event loop.
        signing_key = await asyncio.to_thread(jwks.get_signing_key_from_jwt, token)
        return signing_key.key

    return TokenVerifier(issuer, settings.cognito_app_client_id, resolve)
