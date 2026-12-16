"""Shared FastAPI dependencies: authentication."""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import Unauthenticated
from app.core.security import TokenVerifier, build_cognito_verifier
from app.db.session import get_session
from app.models.user import User
from app.services import users as user_service

_bearer = HTTPBearer(auto_error=False)


@lru_cache
def get_token_verifier() -> TokenVerifier | None:
    return build_cognito_verifier(get_settings())


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    verifier: Annotated[TokenVerifier | None, Depends(get_token_verifier)],
    session: Annotated[AsyncSession, Depends(get_session)],
) -> User:
    """Validate the bearer token and map ``sub`` to an active application user."""
    if credentials is None or verifier is None:
        raise Unauthenticated()
    claims = await verifier.verify(credentials.credentials)
    user = await user_service.get_by_cognito_sub(session, claims["sub"])
    # Unknown and inactive users get the same answer so account existence does not leak.
    # Deactivation takes effect on the next call because this runs on every request (FR-AUTH-005).
    if user is None or not user.is_active:
        raise Unauthenticated()
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
