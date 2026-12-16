"""authorize(): inactive users denied, Admin allowed, everything else denied by default."""

import pytest

from app.core.errors import Forbidden
from app.models.user import User, UserRole
from app.services.access import Action, authorize


def _user(role: UserRole, active: bool = True) -> User:
    return User(
        cognito_sub="s", email="a@example.com", display_name="A", role=role, is_active=active
    )


def test_admin_is_allowed() -> None:
    authorize(_user(UserRole.ADMIN), Action.ADMIN)


@pytest.mark.parametrize("role", [UserRole.MEMBER, UserRole.VIEWER])
def test_non_admins_are_denied_admin_actions(role: UserRole) -> None:
    with pytest.raises(Forbidden):
        authorize(_user(role), Action.ADMIN)


@pytest.mark.parametrize("role", list(UserRole))
def test_inactive_users_are_always_denied(role: UserRole) -> None:
    with pytest.raises(Forbidden):
        authorize(_user(role, active=False), Action.ADMIN)
