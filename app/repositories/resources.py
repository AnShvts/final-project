from sqlalchemy import func, select

from app.models import Resource


class ResourceRepository:
    def __init__(self, session):
        self.session = session

    async def create(self, **values):
        item = Resource(**values)
        self.session.add(item)
        await self.session.flush()
        return item

    async def get(self, resource_id, lock=False):
        query = select(Resource).where(
            Resource.id == resource_id
        )

        if lock:
            query = query.with_for_update()

        return await self.session.scalar(query)

    async def list(self, limit, offset, is_active=None):
        conditions = []

        if is_active is not None:
            conditions.append(
                Resource.is_active == is_active
            )

        total = await self.session.scalar(
            select(func.count())
            .select_from(Resource)
            .where(*conditions)
        )

        rows = await self.session.scalars(
            select(Resource)
            .where(*conditions)
            .order_by(Resource.id)
            .limit(limit)
            .offset(offset)
        )

        return list(rows), total