from datetime import date, datetime
from enum import Enum

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
)


class BookingStatus(str, Enum):
    pending = "pending"
    confirmed = "confirmed"
    cancelled = "cancelled"


class TokenRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class HealthResponse(BaseModel):
    status: str = "ok"


class CreateResourceRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    capacity: int = Field(ge=1, le=500)
    is_active: bool = True


class ResourceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    capacity: int
    is_active: bool
    created_at: datetime


class Pagination(BaseModel):
    total: int
    limit: int
    offset: int
    has_more: bool


class ResourceList(BaseModel):
    data: list[ResourceResponse]
    pagination: Pagination


class CreateBookingRequest(BaseModel):
    resource_id: int = Field(ge=1, le=2**63 - 1)
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    comment: str | None = Field(
        default=None, max_length=500
    )


class BookingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    resource_id: int
    user_id: int
    starts_at: datetime
    ends_at: datetime
    status: BookingStatus
    comment: str | None
    created_at: datetime
    calendar_data_stale: bool


class BookingList(BaseModel):
    data: list[BookingResponse]
    pagination: Pagination


class AvailabilitySlot(BaseModel):
    starts_at: datetime
    ends_at: datetime


class AvailabilityResponse(BaseModel):
    resource_id: int
    date: date
    slots: list[AvailabilitySlot]

class EquipmentKind(str, Enum):
    projector = "projector"
    whiteboard = "whiteboard"
    video_conference = "video_conference"


class CreateEquipmentRequest(BaseModel):
    kind: EquipmentKind


class EquipmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    resource_id: int
    kind: EquipmentKind
    created_at: datetime


class EquipmentList(BaseModel):
    data: list[EquipmentResponse]
    pagination: Pagination