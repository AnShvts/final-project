from app.errors import not_found
from app.repositories.resources import ResourceRepository
from app.schemas import ResourceResponse
from app.services.common import page


class ResourceService:
    def __init__(self, sessions):
        self.sessions = sessions

    async def create(self, principal, data):
        principal.require_admin()

        async with self.sessions.begin() as session:
            item = await ResourceRepository(session).create(
                **data.model_dump()
            )

            return ResourceResponse.model_validate(item)

    async def get(self, resource_id):
        async with self.sessions() as session:
            item = await ResourceRepository(session).get(
                resource_id
            )

            if not item:
                raise not_found("Переговорка не найдена")

            return ResourceResponse.model_validate(item)

    async def list(
        self,
        limit,
        offset,
        is_active=None,
        equipment_kind=None,
    ):
        limit = min(limit, 100)

        async with self.sessions() as session:
            rows, total = await ResourceRepository(session).list(
                limit,
                offset,
                is_active,
                equipment_kind,
            )

            return page(
                [
                    ResourceResponse.model_validate(item)
                    for item in rows
                ],
                total,
                limit,
                offset,
            )