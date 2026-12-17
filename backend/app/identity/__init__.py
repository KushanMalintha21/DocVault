"""Identity provider abstraction (Cognito in production).

Only this package talks to Cognito's admin API, the way only ``storage/`` talks to S3. Tests use a
fake from ``tests/``; there is no fake in the application, because ADR-0008 allows no dev-only
authentication code path.
"""

from typing import Protocol


class IdentityUserExists(Exception):  # noqa: N818  # a condition, not a failure
    """A user with this email already exists in the identity provider."""


class IdentityProvider(Protocol):
    async def create_user(self, email: str) -> str:
        """Create the user, send the invitation email and return the provider's ``sub``.

        Raises ``IdentityUserExists`` or ``IdentityProviderError``.
        """
        ...

    async def find_sub(self, email: str) -> str | None:
        """The ``sub`` of an existing user, or None if there is none."""
        ...

    async def set_enabled(self, email: str, enabled: bool) -> None:
        """Enable or disable sign-in. Disabling also revokes the user's refresh tokens."""
        ...

    async def delete_user(self, email: str) -> None:
        """Remove the user. Used only to undo an invitation whose database write failed."""
        ...
