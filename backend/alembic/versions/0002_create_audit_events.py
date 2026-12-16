"""create audit_events table

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op
from app.db.bootstrap import app_role_name

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "audit_events",
        sa.Column("id", sa.BigInteger(), sa.Identity(always=False), nullable=False),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("actor_id", sa.UUID(), nullable=True),
        sa.Column("actor_email", sa.Text(), nullable=True),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("target_type", sa.Text(), nullable=True),
        sa.Column("target_id", sa.Text(), nullable=True),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("ip", postgresql.INET(), nullable=True),
        sa.Column("user_agent", sa.Text(), nullable=True),
        sa.Column("request_id", sa.Text(), nullable=False),
        sa.Column(
            "details",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default="{}",
            nullable=False,
        ),
        sa.CheckConstraint(
            "outcome IN ('success', 'denied', 'error')", name="ck_audit_events_outcome"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_events_occurred_at", "audit_events", ["occurred_at"])
    op.create_index(
        "ix_audit_events_actor_id_occurred_at", "audit_events", ["actor_id", "occurred_at"]
    )
    op.create_index("ix_audit_events_target", "audit_events", ["target_type", "target_id"])

    # Defense in depth: nobody, including the owner role, can change or remove audit rows
    # until a later migration deliberately replaces this (for example for retention, Phase 3).
    op.execute(
        """
        CREATE FUNCTION audit_events_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'audit_events is append-only';
        END;
        $$
        """
    )
    op.execute(
        "CREATE TRIGGER audit_events_no_change BEFORE UPDATE OR DELETE ON audit_events "
        "FOR EACH ROW EXECUTE FUNCTION audit_events_immutable()"
    )
    op.execute(
        "CREATE TRIGGER audit_events_no_truncate BEFORE TRUNCATE ON audit_events "
        "FOR EACH STATEMENT EXECUTE FUNCTION audit_events_immutable()"
    )

    # FR-AUD-003: the application role can INSERT and SELECT only. The role itself is created by
    # `python -m app.db.bootstrap`; if it already exists, restrict it here too.
    # The name is validated as a plain identifier before it is placed in the statement.
    role = sa.literal(app_role_name())
    role_sql = role.compile(compile_kwargs={"literal_binds": True})
    revoke = (
        "DO $$ BEGIN "  # noqa: S608  # role name validated above, DO blocks cannot take parameters
        f"IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = {role_sql}) THEN "
        "EXECUTE format('REVOKE UPDATE, DELETE, TRUNCATE ON audit_events FROM %I', "
        f"{role_sql}); "
        "END IF; END $$"
    )
    op.execute(sa.text(revoke))


def downgrade() -> None:
    op.execute("DROP TRIGGER audit_events_no_truncate ON audit_events")
    op.execute("DROP TRIGGER audit_events_no_change ON audit_events")
    op.execute("DROP FUNCTION audit_events_immutable()")
    op.drop_table("audit_events")
