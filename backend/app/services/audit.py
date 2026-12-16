"""Audit event writer (FR-AUD-001, FR-AUD-002).

``record()`` only adds the row to the caller's session, so it commits or rolls back together
with the change it describes. Call it from services, never from routers, and for every
state-changing or security-relevant action, including denied attempts.
"""

import uuid
from collections.abc import Mapping
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.request_context import get_client_ip, get_request_id, get_user_agent
from app.models.audit_event import AuditEvent, Outcome
from app.models.user import User

# Audit details are stored in clear and shown to Admins. Never put secrets or tokens in them.
_FORBIDDEN_DETAIL_KEYS = frozenset(
    {"token", "access_token", "id_token", "refresh_token", "password", "secret", "authorization"}
)


async def record(
    session: AsyncSession,
    *,
    action: str,
    outcome: Outcome = Outcome.SUCCESS,
    actor: User | None = None,
    target_type: str | None = None,
    target_id: str | uuid.UUID | None = None,
    details: Mapping[str, Any] | None = None,
) -> AuditEvent:
    """Add an audit event to ``session`` (flushed, not committed).

    ``actor`` is None for system actions and for requests that are not authenticated.
    """
    details = dict(details or {})
    forbidden = _FORBIDDEN_DETAIL_KEYS & {str(key).lower() for key in details}
    if forbidden:
        raise ValueError(f"audit details must not contain secrets: {sorted(forbidden)}")

    event = AuditEvent(
        actor_id=actor.id if actor else None,
        actor_email=actor.email if actor else None,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        outcome=outcome.value,
        ip=get_client_ip(),
        user_agent=get_user_agent(),
        request_id=get_request_id(),
        details=details,
    )
    session.add(event)
    await session.flush()
    return event
