from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from bot.infrastructure.database.requests import get_user_role

class DbSessionMiddleware(BaseMiddleware):
    def __init__(self, session_pool):
        super().__init__()
        self.session_pool = session_pool

    async def __call__(self, handler, event, data):
        async with self.session_pool() as session:
            data["session"] = session
            return await handler(event, data)

class RoleMiddleware(BaseMiddleware):
    async def __call__(self, handler, event, data):
        session = data.get("session")
        if session and event.from_user:
            role = await get_user_role(session, event.from_user.id)
            data["role"] = role
        return await handler(event, data)
