"""In-memory stand-in for the identity provider (NFR-PORT-001: tests never call AWS)."""

from app.core.errors import IdentityProviderError
from app.identity import IdentityUserExists


class FakeIdentityProvider:
    def __init__(self) -> None:
        self.accounts: dict[str, dict[str, object]] = {}
        self.calls: list[tuple[str, str]] = []
        self.fixed_sub: str | None = None  # make create_user return this sub every time
        self.fail_create = False
        self.fail_enable = False
        self.fail_disable = False
        self.fail_delete = False
        self._counter = 0

    async def create_user(self, email: str) -> str:
        self.calls.append(("create", email))
        if self.fail_create:
            raise IdentityProviderError("The identity provider could not create the user")
        if email in self.accounts:
            raise IdentityUserExists(email)
        self._counter += 1
        sub = self.fixed_sub or f"fake-sub-{self._counter}"
        self.accounts[email] = {"sub": sub, "enabled": True}
        return sub

    async def find_sub(self, email: str) -> str | None:
        self.calls.append(("find", email))
        account = self.accounts.get(email)
        return str(account["sub"]) if account else None

    async def set_enabled(self, email: str, enabled: bool) -> None:
        self.calls.append(("enable" if enabled else "disable", email))
        if (enabled and self.fail_enable) or (not enabled and self.fail_disable):
            raise IdentityProviderError("The identity provider could not change the user")
        self.accounts[email]["enabled"] = enabled

    async def delete_user(self, email: str) -> None:
        self.calls.append(("delete", email))
        if self.fail_delete:
            raise IdentityProviderError("The identity provider could not delete the user")
        self.accounts.pop(email, None)
