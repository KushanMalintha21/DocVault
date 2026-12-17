"""Create the first Admin: ``python -m app.cli.create_admin EMAIL --name "Full Name"``.

Needs the same environment as the API (``DATABASE_URL``, ``COGNITO_USER_POOL_ID``) and AWS
credentials that may call Cognito's admin API. If the email already has an account in the user
pool, that account is linked instead of creating a new one.
"""

import argparse
import asyncio
import sys

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import DomainError
from app.db.session import get_engine
from app.identity.cognito import build_identity_provider
from app.services import users as user_service


async def run(email: str, name: str) -> int:
    idp = build_identity_provider(get_settings())
    if idp is None:
        print("COGNITO_USER_POOL_ID is not set.", file=sys.stderr)  # noqa: T201
        return 2
    engine = get_engine()
    try:
        async with AsyncSession(engine, expire_on_commit=False) as session:
            user = await user_service.bootstrap_admin(session, idp, email=email, display_name=name)
        print(f"Admin {user.email} created (id {user.id}).")  # noqa: T201
        return 0
    except DomainError as exc:
        print(f"Failed: {exc.detail}", file=sys.stderr)  # noqa: T201
        return 1
    finally:
        await engine.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description="Create the first DocVault Admin.")
    parser.add_argument("email")
    parser.add_argument("--name", required=True, help="Display name")
    args = parser.parse_args()
    sys.exit(asyncio.run(run(args.email, args.name)))


if __name__ == "__main__":
    main()
