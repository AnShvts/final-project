from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import (
    JSONB,
    UUID as PGUUID,
    ExcludeConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True
    )
    username: Mapped[str] = mapped_column(
        String(64), unique=True
    )
    password_hash: Mapped[str] = mapped_column(String(256))
    role: Mapped[str] = mapped_column(String(16))

    __table_args__ = (
        CheckConstraint(
            "role IN ('employee', 'admin')",
            name="ck_user_role",
        ),
    )


class Resource(Base):
    __tablename__ = "resources"

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True
    )
    name: Mapped[str] = mapped_column(String(120))
    capacity: Mapped[int]

    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true")
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    __table_args__ = (
        CheckConstraint(
            "capacity BETWEEN 1 AND 500",
            name="ck_resource_capacity",
        ),
        Index(
            "ix_resources_active_id",
            "is_active",
            "id",
        ),
    )

class Booking(Base):
    __tablename__ = "bookings"

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True
    )
    resource_id: Mapped[int] = mapped_column(
        ForeignKey("resources.id")
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id")
    )
    starts_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )
    ends_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True)
    )
    status: Mapped[str] = mapped_column(
        String(16),
        default="pending",
        server_default="pending",
    )
    comment: Mapped[str | None] = mapped_column(String(500))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    calendar_data_stale: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending','confirmed','cancelled')",
            name="ck_booking_status",
        ),
        CheckConstraint(
            "ends_at - starts_at BETWEEN "
            "interval '15 minutes' AND interval '8 hours'",
            name="ck_booking_duration",
        ),
        ExcludeConstraint(
            (func.int8range(resource_id, resource_id, "[]"), "&&"),
            (func.tstzrange(starts_at, ends_at, "[)"), "&&"),
            where=text("status IN ('pending','confirmed')"),
            using="gist",
            name="ex_booking_overlap",
        ),
        Index("ix_bookings_user_starts", "user_id", "starts_at", "id"),
        Index("ix_bookings_user_created", "user_id", "created_at", "id"),
        Index("ix_bookings_user_status", "user_id", "status", "ends_at"),
        Index("ix_bookings_resource_starts", "resource_id", "starts_at"),
        Index(
            "ix_bookings_pending_created",
            "created_at",
            postgresql_where=text("status = 'pending'"),
        ),
    )

class IdempotencyRecord(Base):
    __tablename__ = "idempotency_records"

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        primary_key=True,
    )
    key: Mapped[UUID] = mapped_column(
        PGUUID(as_uuid=True),
        primary_key=True,
    )
    fingerprint: Mapped[str] = mapped_column(String(64))

    booking_id: Mapped[int] = mapped_column(
        ForeignKey("bookings.id")
    )
    response: Mapped[dict] = mapped_column(JSONB)

class Equipment(Base):
    __tablename__ = "equipment"

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True
    )

    resource_id: Mapped[int] = mapped_column(
        ForeignKey("resources.id")
    )

    kind: Mapped[str] = mapped_column(String(24))

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )

    __table_args__ = (
        UniqueConstraint(
            "resource_id",
            "kind",
            name="uq_equipment_resource_kind",
        ),
        CheckConstraint(
            "kind IN ('projector','whiteboard','video_conference')",
            name="ck_equipment_kind",
        ),
        Index(
            "ix_equipment_kind_resource",
            "kind",
            "resource_id",
        ),
    )