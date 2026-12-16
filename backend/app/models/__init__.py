"""Import every model module here so Alembic autogenerate sees it."""

from app.models.audit_event import AuditEvent, Outcome
from app.models.user import User, UserRole

__all__ = ["AuditEvent", "Outcome", "User", "UserRole"]
