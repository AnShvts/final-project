from sqlalchemy import select

from app.models import User


class UserRepository:
    def __init__(self, session):
        self.session = session

    async def by_username(self, username):
        return await self.session.scalar(
            select(User).where(User.username == username)
        )

    async def get(self, user_id, lock=False):
        query = select(User).where(User.id == user_id)

        if lock:
            query = query.with_for_update()

        return await self.session.scalar(query)