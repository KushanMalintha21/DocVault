"""Admin user management: invite, list, change role or active state (API_DESIGN.md section 2)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.deps import CurrentUser, IdentityProviderDep, SessionDep
from app.schemas.problem import problem_responses
from app.schemas.user import InviteUserRequest, ListUsersQuery, UpdateUserRequest, UserList, UserOut
from app.services import users as user_service

router = APIRouter(prefix="/admin/users", tags=["admin"])


@router.post(
    "",
    response_model=UserOut,
    status_code=status.HTTP_201_CREATED,
    responses=problem_responses(409, 502, 503),
)
async def invite_user(
    body: InviteUserRequest, actor: CurrentUser, session: SessionDep, idp: IdentityProviderDep
) -> UserOut:
    """Invite a user. The identity provider emails them a temporary password."""
    user = await user_service.invite_user(
        session, idp, actor, email=body.email, display_name=body.display_name, role=body.role
    )
    return UserOut.model_validate(user)


@router.get("", response_model=UserList, responses=problem_responses(400))
async def list_users(
    actor: CurrentUser,
    session: SessionDep,
    query: Annotated[ListUsersQuery, Query()],
) -> UserList:
    users, next_cursor = await user_service.list_users(
        session, actor, limit=query.limit, cursor=query.cursor
    )
    return UserList(items=[UserOut.model_validate(u) for u in users], next_cursor=next_cursor)


@router.patch("/{user_id}", response_model=UserOut, responses=problem_responses(404, 409, 502))
async def update_user(
    user_id: uuid.UUID,
    body: UpdateUserRequest,
    actor: CurrentUser,
    session: SessionDep,
    idp: IdentityProviderDep,
) -> UserOut:
    changes = body.model_dump(exclude_unset=True)
    user = await user_service.update_user(session, idp, actor, user_id, changes)
    return UserOut.model_validate(user)
