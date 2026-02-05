from aiogram.filters import BaseFilter
from aiogram.types import Message
from bot.infrastructure.database.models import UserRole

class IsCurator(BaseFilter):
    async def __call__(self, message: Message, **kwargs) -> bool:
        # Достаем роль безопасно из словаря аргументов
        role = kwargs.get("role")
        return role == UserRole.CURATOR

class IsModerator(BaseFilter):
    async def __call__(self, message: Message, **kwargs) -> bool:
        role = kwargs.get("role")
        return role in [UserRole.MODERATOR, UserRole.CURATOR]
