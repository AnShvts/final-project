from sqlalchemy.exc import IntegrityError

from app.errors import DomainError, not_found
from app.repositories.equipment import EquipmentRepository
from app.repositories.resources import ResourceRepository
from app.schemas import EquipmentResponse
from app.services.common import page, sqlstate


class EquipmentService:
    def __init__(self, sessions):
        self.sessions = sessions

    async def add(self, principal, resource_id, data):
        principal.require_admin()

        try:
            async with self.sessions.begin() as session:
                room = await ResourceRepository(session).get(
                    resource_id, lock=True
                )

                if room is None:
                    raise not_found("Переговорка не найдена")

                if not room.is_active:
                    raise DomainError(
                        "RESOURCE_INACTIVE",
                        "Нельзя добавлять оборудование "
                        "в неактивную переговорку",
                    )

                repo = EquipmentRepository(session)

                if await repo.by_kind(
                    resource_id, data.kind.value
                ):
                    raise DomainError(
                        "EQUIPMENT_EXISTS",
                        "Такое оборудование уже есть в переговорке",
                    )

                item = await repo.create(
                    resource_id, data.kind.value
                )

                return EquipmentResponse.model_validate(item)

        except IntegrityError as exc:
            if sqlstate(exc) == "23505":
                raise DomainError(
                    "EQUIPMENT_EXISTS",
                    "Такое оборудование уже есть в переговорке",
                ) from None

            raise

    async def list(self, resource_id, limit, offset):
        limit = min(limit, 100)

        async with self.sessions() as session:
            if not await ResourceRepository(session).get(
                resource_id
            ):
                raise not_found("Переговорка не найдена")

            rows, total = await EquipmentRepository(
                session
            ).list(resource_id, limit, offset)

            return page(
                [
                    EquipmentResponse.model_validate(x)
                    for x in rows
                ],
                total,
                limit,
                offset,
            )