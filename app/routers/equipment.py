from fastapi import APIRouter, Depends

from app.routers.dependencies import (
    CurrentUser,
    Limit,
    Offset,
    equipment_service,
    resource_service,
)
from app.routers.resources import ResourceId
from app.schemas import (
    CreateEquipmentRequest,
    EquipmentKind,
    EquipmentList,
    EquipmentResponse,
    ResourceList,
)


router = APIRouter(tags=["equipment"])


@router.post(
    "/resources/{resource_id}/equipment",
    response_model=EquipmentResponse,
    status_code=201,
    operation_id="addEquipment",
)
async def add_equipment(
    resource_id: ResourceId,
    data: CreateEquipmentRequest,
    user: CurrentUser,
    service=Depends(equipment_service),
):
    return await service.add(user, resource_id, data)


@router.get(
    "/resources/{resource_id}/equipment",
    response_model=EquipmentList,
    operation_id="listEquipment",
)
async def list_equipment(
    resource_id: ResourceId,
    user: CurrentUser,
    limit: Limit = 20,
    offset: Offset = 0,
    service=Depends(equipment_service),
):
    return await service.list(
        resource_id, limit, offset
    )


@router.get(
    "/equipment/resources",
    response_model=ResourceList,
    operation_id="filterResourcesByEquipment",
)
async def filter_resources(
    kind: EquipmentKind,
    user: CurrentUser,
    limit: Limit = 20,
    offset: Offset = 0,
    is_active: bool | None = None,
    service=Depends(resource_service),
):
    return await service.list(
        limit,
        offset,
        is_active,
        equipment_kind=kind.value,
    )