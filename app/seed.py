import asyncio

from sqlalchemy.dialects.postgresql import insert

from app.config import get_settings
from app.db import make_database
from app.models import User
from app.security import hash_password


async def seed():
    settings = get_settings()
    engine, sessions = make_database(settings.database_url)

    try:
        for username, password, role in (
            ("alice", settings.alice_password, "employee"),
            ("bob", settings.bob_password, "employee"),
            ("admin", settings.admin_password, "admin"),
        ):
            hashed = await asyncio.to_thread(
                hash_password,
                password.get_secret_value()
            )

            async with sessions.begin() as session:
                await session.execute(
                    insert(User)
                    .values(
                        username=username,
                        password_hash=hashed,
                        role=role,
                    )
                    .on_conflict_do_nothing(
                        index_elements=["username"]
                    )
                )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())