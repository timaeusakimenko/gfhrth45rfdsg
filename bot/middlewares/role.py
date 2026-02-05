from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from bot.infrastructure.database.requests import get_user_role

class RoleMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[Any, Dict[str, Any]], Awaitable[Any]],
        event: Any,
        data: Dict[str, Any]
    ) -> Any:
        session = data.get("session")
        # Если это сообщение и есть сессия
        if session and event.from_user:
            role = await get_user_role(session, event.from_user.id)
            data["role"] = role
        return await handler(event, data)
