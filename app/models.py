from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    String,
    func,
    text,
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