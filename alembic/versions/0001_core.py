"""Создание основных таблиц сервиса бронирования."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "0001_core"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "users",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("username", sa.String(64), nullable=False, unique=True),
        sa.Column("password_hash", sa.String(256), nullable=False),
        sa.Column("role", sa.String(16), nullable=False),
        sa.CheckConstraint(
            "role IN ('employee', 'admin')",
            name="ck_user_role",
        ),
    )

    op.create_table(
        "resources",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "capacity BETWEEN 1 AND 500",
            name="ck_resource_capacity",
        ),
    )

    op.create_index(
        "ix_resources_active_id",
        "resources",
        ["is_active", "id"],
    )

    op.create_table(
        "bookings",
        sa.Column("id", sa.BigInteger(), primary_key=True),
        sa.Column(
            "resource_id",
            sa.BigInteger(),
            sa.ForeignKey("resources.id"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.BigInteger(),
            sa.ForeignKey("users.id"),
            nullable=False,
        ),
        sa.Column(
            "starts_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "ends_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "status",
            sa.String(16),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("comment", sa.String(500), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "calendar_data_stale",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.CheckConstraint(
            "status IN ('pending','confirmed','cancelled')",
            name="ck_booking_status",
        ),
        sa.CheckConstraint(
            "ends_at - starts_at BETWEEN "
            "interval '15 minutes' AND interval '8 hours'",
            name="ck_booking_duration",
        ),
    )

    op.execute("""
        ALTER TABLE bookings
        ADD CONSTRAINT ex_booking_overlap
        EXCLUDE USING gist (
            int8range(resource_id, resource_id, '[]') WITH &&,
            tstzrange(starts_at, ends_at, '[)') WITH &&
        )
        WHERE (status IN ('pending', 'confirmed'))
    """)

    op.create_index(
        "ix_bookings_user_starts",
        "bookings",
        ["user_id", "starts_at", "id"],
    )

    op.create_index(
        "ix_bookings_user_created",
        "bookings",
        ["user_id", "created_at", "id"],
    )

    op.create_index(
        "ix_bookings_user_status",
        "bookings",
        ["user_id", "status", "ends_at"],
    )

    op.create_index(
        "ix_bookings_resource_starts",
        "bookings",
        ["resource_id", "starts_at"],
    )

    op.create_index(
        "ix_bookings_pending_created",
        "bookings",
        ["created_at"],
        postgresql_where=sa.text("status = 'pending'"),
    )

    op.create_table(
        "idempotency_records",
        sa.Column(
            "user_id",
            sa.BigInteger(),
            sa.ForeignKey("users.id"),
            primary_key=True,
        ),
        sa.Column(
            "key",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
        ),
        sa.Column(
            "fingerprint",
            sa.String(64),
            nullable=False,
        ),
        sa.Column(
            "booking_id",
            sa.BigInteger(),
            sa.ForeignKey("bookings.id"),
            nullable=False,
        ),
        sa.Column(
            "response",
            postgresql.JSONB(),
            nullable=False,
        ),
    )


def downgrade():
    op.drop_table("idempotency_records")
    op.drop_table("bookings")
    op.drop_table("resources")
    op.drop_table("users")