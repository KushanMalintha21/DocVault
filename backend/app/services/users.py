"""User provisioning and administration (FR-AUTH-002, FR-AUTH-005).

Users are invited by an Admin: the identity provider creates the account and emails the invitation,
and a row in ``users`` links the provider's ``sub`` to the application role. Nothing here lets a
user sign themselves up. ``authorize()`` is the only permission check; every change writes an audit
event in the same transaction, including denied attempts.
"""

import logging
import uuid
from typing import Any

from sqlalchemy import select, tuple_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflict, Forbidden, IdentityProviderError, NotFound
from app.core.pagination import decode_cursor, encode_cursor
from app.identity import IdentityProvider, IdentityUserExists
from app.models.audit_event import Outcome
from app.models.user import User, UserRole
from app.services import audit
from app.services.access import Action, authorize

logger = logging.getLogger(__name__)


async def get_by_cognito_sub(session: AsyncSession, sub: str) -> User | None:
    result = await session.execute(select(User).where(User.cognito_sub == sub))
    return result.scalar_one_or_none()


async def _require_admin(session: AsyncSession, actor: User, action: str, **details: Any) -> None:
    """Authorize an administration action; a denial is audited before it is raised."""
    try:
        authorize(actor, Action.ADMIN)
    except Forbidden:
        await audit.record(
            session,
            action=action,
            outcome=Outcome.DENIED,
            actor=actor,
            target_type="user",
            details=details,
        )
        await session.commit()
        raise


def normalize_email(email: str) -> str:
    return email.strip().lower()


async def _create(
    session: AsyncSession,
    idp: IdentityProvider,
    *,
    actor: User | None,
    email: str,
    display_name: str,
    role: UserRole,
    adopt_existing: bool,
) -> User:
    """Create the provider account and the application user. No permission check: callers decide."""
    email = normalize_email(email)
    taken = await session.scalar(select(User.id).where(User.email == email))
    if taken is not None:
        raise Conflict("A user with this email already exists")

    created_in_provider = False
    adopted = False
    try:
        sub = await idp.create_user(email)
        created_in_provider = True
    except IdentityUserExists:
        if not adopt_existing:
            raise Conflict("This email already has an account in the identity provider") from None
        found = await idp.find_sub(email)
        if found is None:
            raise IdentityProviderError("The identity provider could not find the user") from None
        sub, adopted = found, True

    user = User(cognito_sub=sub, email=email, display_name=display_name, role=role)
    try:
        session.add(user)
        await session.flush()
        await audit.record(
            session,
            action="user.invite",
            actor=actor,
            target_type="user",
            target_id=user.id,
            details={"email": email, "role": role.value, "adopted_existing": adopted},
        )
        await session.commit()
    except IntegrityError:
        await session.rollback()
        await _undo_invitation(idp, email, created_in_provider)
        raise Conflict("A user with this email already exists") from None
    except Exception:
        await session.rollback()
        await _undo_invitation(idp, email, created_in_provider)
        raise
    return user


async def _undo_invitation(idp: IdentityProvider, email: str, created_in_provider: bool) -> None:
    """Do not leave a provider account behind when the database write failed."""
    if not created_in_provider:
        return
    try:
        await idp.delete_user(email)
    except IdentityProviderError:
        logger.error("Could not remove the identity-provider account after a failed invite")


async def invite_user(
    session: AsyncSession,
    idp: IdentityProvider,
    actor: User,
    *,
    email: str,
    display_name: str,
    role: UserRole,
) -> User:
    await _require_admin(session, actor, "user.invite", email=normalize_email(email))
    return await _create(
        session,
        idp,
        actor=actor,
        email=email,
        display_name=display_name,
        role=role,
        adopt_existing=False,
    )


async def bootstrap_admin(
    session: AsyncSession, idp: IdentityProvider, *, email: str, display_name: str
) -> User:
    """Create the first Admin from the command line. Trusted: whoever runs it has the database.

    An account that already exists in the provider (for example created by hand) is adopted.
    """
    return await _create(
        session,
        idp,
        actor=None,
        email=email,
        display_name=display_name,
        role=UserRole.ADMIN,
        adopt_existing=True,
    )


async def list_users(
    session: AsyncSession, actor: User, *, limit: int, cursor: str | None
) -> tuple[list[User], str | None]:
    await _require_admin(session, actor, "user.list")
    query = select(User).order_by(User.created_at, User.id).limit(limit + 1)
    if cursor is not None:
        created_at, row_id = decode_cursor(cursor)
        query = query.where(tuple_(User.created_at, User.id) > tuple_(created_at, row_id))
    rows = list((await session.scalars(query)).all())
    page = rows[:limit]
    next_cursor = encode_cursor(page[-1].created_at, page[-1].id) if len(rows) > limit else None
    return page, next_cursor


async def update_user(
    session: AsyncSession,
    idp: IdentityProvider,
    actor: User,
    user_id: uuid.UUID,
    changes: dict[str, Any],
) -> User:
    """Apply ``display_name``, ``role`` and ``is_active`` changes (only the keys present)."""
    await _require_admin(session, actor, "user.update", target=str(user_id))
    user = await session.get(User, user_id)
    if user is None:
        raise NotFound("User not found")

    new_role: UserRole | None = changes.get("role")
    new_active: bool | None = changes.get("is_active")
    if user.id == actor.id and (
        (new_role is not None and new_role is not UserRole.ADMIN) or new_active is False
    ):
        # Without this rule the last Admin could lock everyone out of administration.
        await audit.record(
            session,
            action="user.update",
            outcome=Outcome.DENIED,
            actor=actor,
            target_type="user",
            target_id=user.id,
            details={"reason": "self_demotion_or_deactivation"},
        )
        await session.commit()
        raise Conflict("You cannot deactivate or demote your own account")

    diff: dict[str, dict[str, Any]] = {}
    for field in ("display_name", "role", "is_active"):
        if (
            field in changes
            and changes[field] is not None
            and changes[field] != getattr(user, field)
        ):
            old, new = getattr(user, field), changes[field]
            diff[field] = {
                "from": old.value if isinstance(old, UserRole) else old,
                "to": new.value if isinstance(new, UserRole) else new,
            }
    if not diff:
        return user

    reactivating = "is_active" in diff and diff["is_active"]["to"] is True
    deactivating = "is_active" in diff and diff["is_active"]["to"] is False
    if reactivating:
        # Enable sign-in first: if the provider refuses, nothing has changed and the Admin retries.
        await idp.set_enabled(user.email, True)

    for field in diff:
        setattr(user, field, changes[field])
    await audit.record(
        session,
        action="user.update",
        actor=actor,
        target_type="user",
        target_id=user.id,
        details={"changes": diff},
    )
    await session.commit()

    if deactivating:
        # The database flag already blocks every API call (FR-AUTH-005). Disabling the provider
        # account as well is defence in depth, so a provider outage must not undo the deactivation.
        try:
            await idp.set_enabled(user.email, False)
        except IdentityProviderError:
            logger.error(
                "User %s is deactivated but the identity provider was not updated", user.id
            )
            await audit.record(
                session,
                action="user.update",
                outcome=Outcome.ERROR,
                actor=actor,
                target_type="user",
                target_id=user.id,
                details={"reason": "identity_provider_not_disabled"},
            )
            await session.commit()
    return user
