import asyncio
from dataclasses import dataclass

from app.errors import unauthorized, forbidden
from app.repositories.users import UserRepository
from app.security import (
    decode_token,
    issue_token,
    verify_password,
)


@dataclass(frozen=True)
class Principal:
    id: int
    role: str

    def require_admin(self):
        if self.role != "admin":
            raise forbidden(
                "Операция доступна только администратору"
            )


class AuthService:
    def __init__(self, sessions, settings):
        self.sessions = sessions
        self.settings = settings

    async def login(self, username, password):
        async with self.sessions() as session:
            user = await UserRepository(session).by_username(
                username
            )

        stored = (
            user.password_hash
            if user
            else "00" * 16 + ":" + "00" * 32
        )

        valid = await asyncio.to_thread(
            verify_password,
            password,
            stored,
        )

        if not user or not valid:
            raise unauthorized()

        return issue_token(
            user.id,
            self.settings.token_secret.get_secret_value(),
            self.settings.token_ttl_seconds,
        )

    async def authenticate(self, token):
        user_id = decode_token(
            token,
            self.settings.token_secret.get_secret_value(),
        )

        async with self.sessions() as session:
            user = await UserRepository(session).get(user_id)

            if user is None:
                raise unauthorized()

            return Principal(user.id, user.role)