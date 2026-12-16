"""Create the restricted application database role (FR-AUD-003, DATA_MODEL.md section 3).

Run once per database by the owner role (the same role that runs migrations)::

    python -m app.db.bootstrap

The application connects as ``APP_DB_ROLE`` (default ``docvault_app``), which can read and write
ordinary tables but never update, delete or truncate ``audit_events``. Idempotent: safe to run
again after new migrations. Environment: ``MIGRATION_DATABASE_URL`` (owner connection) and
``APP_DB_PASSWORD``; ``APP_DB_ROLE`` is optional.
"""

import asyncio
import os
import re

import asyncpg
from sqlalchemy.engine import make_url

_IDENTIFIER = re.compile(r"^[a-z_][a-z0-9_]*$")


def app_role_name() -> str:
    role = os.environ.get("APP_DB_ROLE", "docvault_app")
    if not _IDENTIFIER.match(role):
        raise ValueError(f"invalid APP_DB_ROLE: {role!r}")
    return role


async def bootstrap(owner_url: str, app_password: str) -> None:
    url = make_url(owner_url)
    conn = await asyncpg.connect(
        user=url.username,
        password=url.password,
        host=url.host,
        port=url.port or 5432,
        database=url.database,
    )
    role = app_role_name()
    try:
        async with conn.transaction():
            exists = await conn.fetchval("SELECT 1 FROM pg_roles WHERE rolname = $1", role)
            verb = "ALTER" if exists else "CREATE"
            stmt = await conn.fetchval(
                "SELECT format($1 || ' ROLE %I LOGIN PASSWORD %L', $2::text, $3::text)",
                verb,
                role,
                app_password,
            )
            await conn.execute(stmt)
            db = await conn.fetchval("SELECT quote_ident(current_database())")
            ident = await conn.fetchval("SELECT quote_ident($1::text)", role)
            await conn.execute(f"GRANT CONNECT ON DATABASE {db} TO {ident}")
            await conn.execute(f"GRANT USAGE ON SCHEMA public TO {ident}")
            await conn.execute(
                f"GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {ident}"
            )
            await conn.execute(f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {ident}")
            # Tables created by later migrations (run by the owner) get the same grants.
            await conn.execute(
                "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
                f"GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {ident}"
            )
            await conn.execute(
                "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
                f"GRANT USAGE, SELECT ON SEQUENCES TO {ident}"
            )
            # The audit trail is append-only for the application.
            if await conn.fetchval("SELECT to_regclass('public.audit_events')"):
                await conn.execute(
                    f"REVOKE UPDATE, DELETE, TRUNCATE ON public.audit_events FROM {ident}"
                )
    finally:
        await conn.close()


def main() -> None:
    owner_url = os.environ["MIGRATION_DATABASE_URL"]
    password = os.environ["APP_DB_PASSWORD"]
    asyncio.run(bootstrap(owner_url, password))
    print(f"application role {app_role_name()!r} is ready")  # noqa: T201


if __name__ == "__main__":
    main()
