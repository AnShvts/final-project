from sqlalchemy import func, select

from app.models import Equipment


class EquipmentRepository:
    def __init__(self, session):
        self.session = session

    async def by_kind(self, resource_id, kind):
        return await self.session.scalar(
            select(Equipment).where(
                Equipment.resource_id == resource_id,
                Equipment.kind == kind,
            )
        )

    async def create(self, resource_id, kind):
        item = Equipment(
            resource_id=resource_id,
            kind=kind,
        )

        self.session.add(item)
        await self.session.flush()

        return item

    async def list(self, resource_id, limit, offset):
        condition = Equipment.resource_id == resource_id

        total = await self.session.scalar(
            select(func.count())
            .select_from(Equipment)
            .where(condition)
        )

        items = await self.session.scalars(
            select(Equipment)
            .where(condition)
            .order_by(Equipment.id)
            .limit(limit)
            .offset(offset)
        )

        return list(items), total