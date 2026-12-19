"""Добавление оборудования переговорок."""

from alembic import op
import sqlalchemy as sa


revision = "0002_equipment"
down_revision = "0001_core"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "equipment",
        sa.Column(
            "id",
            sa.BigInteger(),
            primary_key=True,
        ),
        sa.Column(
            "resource_id",
            sa.BigInteger(),
            sa.ForeignKey("resources.id"),
            nullable=False,
        ),
        sa.Column(
            "kind",
            sa.String(24),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "resource_id",
            "kind",
            name="uq_equipment_resource_kind",
        ),
        sa.CheckConstraint(
            "kind IN ('projector','whiteboard','video_conference')",
            name="ck_equipment_kind",
        ),
    )

    op.create_index(
        "ix_equipment_kind_resource",
        "equipment",
        ["kind", "resource_id"],
    )


def downgrade():
    op.drop_table("equipment")