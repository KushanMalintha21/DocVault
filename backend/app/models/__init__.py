"""Import every model module here so Alembic autogenerate sees it."""

from app.models.user import User, UserRole

__all__ = ["User", "UserRole"]
