from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter, Depends, Header, Path, Query, Response
)
from pydantic import AwareDatetime

from app.routers.dependencies import (
    CurrentUser,
    Limit,
    Offset,
    booking_service,
)
from app.schemas import (
    BookingList,
    BookingResponse,
    BookingStatus,
    CreateBookingRequest,
)


router = APIRouter(
    prefix="/bookings",
    tags=["bookings"],
)

BookingId = Annotated[int, Path(ge=1, le=2**63 - 1)]


@router.get(
    "",
    response_model=BookingList,
    operation_id="listBookings",
)
async def list_bookings(
    user: CurrentUser,
    limit: Limit = 20,
    offset: Offset = 0,
    resource_id: Annotated[
        int | None, Query(ge=1, le=2**63 - 1)
    ] = None,
    status: BookingStatus | None = None,
    from_dt: Annotated[
        AwareDatetime | None, Query(alias="from")
    ] = None,
    to_dt: Annotated[
        AwareDatetime | None, Query(alias="to")
    ] = None,
    sort: str = "starts_at",
    service=Depends(booking_service),
):
    return await service.list(
        user,
        limit,
        offset,
        resource_id,
        status,
        from_dt,
        to_dt,
        sort,
    )


@router.post(
    "",
    response_model=BookingResponse,
    status_code=201,
    operation_id="createBooking",
)
async def create_booking(
    data: CreateBookingRequest,
    response: Response,
    user: CurrentUser,
    key: Annotated[
        UUID, Header(alias="Idempotency-Key")
    ],
    service=Depends(booking_service),
):
    created = await service.create(user, data, key)

    response.headers["Location"] = (
        f"/api/v1/bookings/{created.id}"
    )

    return created


@router.get(
    "/{booking_id}",
    response_model=BookingResponse,
    operation_id="getBooking",
)
async def get_booking(
    booking_id: BookingId,
    user: CurrentUser,
    service=Depends(booking_service),
):
    return await service.get(user, booking_id)


@router.post(
    "/{booking_id}/confirm",
    response_model=BookingResponse,
    operation_id="confirmBooking",
)
async def confirm_booking(
    booking_id: BookingId,
    user: CurrentUser,
    service=Depends(booking_service),
):
    return await service.transition(
        user, booking_id, "confirmed"
    )


@router.post(
    "/{booking_id}/cancel",
    response_model=BookingResponse,
    operation_id="cancelBooking",
)
async def cancel_booking(
    booking_id: BookingId,
    user: CurrentUser,
    service=Depends(booking_service),
):
    return await service.transition(
        user, booking_id, "cancelled"
    )