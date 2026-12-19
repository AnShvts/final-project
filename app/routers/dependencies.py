from typing import Annotated

from fastapi import Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.errors import unauthorized
from app.services.auth import Principal


bearer = HTTPBearer(auto_error=False)


def auth_service(request: Request):
    return request.app.state.auth


def resource_service(request: Request):
    return request.app.state.resources


async def current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer),
    ],
    service=Depends(auth_service),
) -> Principal:
    if (
        credentials is None
        or credentials.scheme.lower() != "bearer"
    ):
        raise unauthorized()

    return await service.authenticate(
        credentials.credentials
    )


CurrentUser = Annotated[Principal, Depends(current_user)]
Limit = Annotated[int, Query(ge=1)]
Offset = Annotated[int, Query(ge=0, le=2**63 - 1)]

def booking_service(request: Request):
    return request.app.state.bookings

def equipment_service(request: Request):
    return request.app.state.equipment