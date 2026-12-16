"""The single authorization entry point (CLAUDE.md section 4, SECURITY.md section 3).

Routers never inline permission checks. Resource-level (folder and document) rules from
DATA_MODEL.md section 4 are added with the folders slice; until then anything resource-scoped
is denied by default.
"""

import enum
from typing import Any

from app.core.errors import Forbidden
from app.models.user import User, UserRole


class Action(enum.StrEnum):
    ADMIN = "admin"  # global administration: users, groups, metadata definitions


def authorize(user: User, action: Action, resource: Any | None = None) -> None:
    """Raise ``Forbidden`` unless ``user`` may perform ``action``. Deny by default."""
    if not user.is_active:
        raise Forbidden("User is inactive")
    if user.role is UserRole.ADMIN:
        return
    raise Forbidden("Not allowed")
