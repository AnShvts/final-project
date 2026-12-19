from typing import Annotated

from fastapi import APIRouter, Depends, Path, Response

from app.routers.dependencies import (
    CurrentUser,
    Limit,
    Offset,
    resource_service,
)
from app.schemas import (
    CreateResourceRequest,
    ResourceList,
    ResourceResponse,
)


router = APIRouter(
    prefix="/resources",
    tags=["resources"],
)

ResourceId = Annotated[int, Path(ge=1, le=2**63 - 1)]


@router.get(
    "",
    response_model=ResourceList,
    operation_id="listResources",
)
async def list_resources(
    user: CurrentUser,
    limit: Limit = 20,
    offset: Offset = 0,
    is_active: bool | None = None,
    service=Depends(resource_service),
):
    return await service.list(limit, offset, is_active)


@router.post(
    "",
    response_model=ResourceResponse,
    status_code=201,
    operation_id="createResource",
)
async def create_resource(
    data: CreateResourceRequest,
    response: Response,
    user: CurrentUser,
    service=Depends(resource_service),
):
    created = await service.create(user, data)

    response.headers["Location"] = (
        f"/api/v1/resources/{created.id}"
    )

    return created


@router.get(
    "/{resource_id}",
    response_model=ResourceResponse,
    operation_id="getResource",
)
async def get_resource(
    resource_id: ResourceId,
    user: CurrentUser,
    service=Depends(resource_service),
):
    return await service.get(resource_id)