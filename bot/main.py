import asyncio
import logging
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from bot.config import config
from bot.infrastructure.database.engine import create_db, session_maker
import bot.infrastructure.logger
from bot.middlewares.db import DbSessionMiddleware
from bot.middlewares.role import RoleMiddleware
from bot.handlers import auth, payouts, moderator, admin

async def main():
    logging.basicConfig(level=logging.INFO)
    await create_db()

    bot = Bot(token=config.BOT_TOKEN.get_secret_value())
    dp = Dispatcher(storage=MemoryStorage())

    # 1. СЕССИЯ БД (Самая первая)
    # Регистрируем на update, чтобы сессия была доступна вообще везде
    dp.update.outer_middleware(DbSessionMiddleware(session_maker))

    # 2. РОЛИ (Вторая по очереди)
    # !!! ВАЖНО: Используем outer_middleware !!!
    # Это гарантирует, что роль определится ДО проверки фильтров (IsCurator)
    role_middleware = RoleMiddleware()
    dp.message.outer_middleware(role_middleware)
    dp.callback_query.outer_middleware(role_middleware)

    # 3. РОУТЕРЫ
    dp.include_router(admin.router)
    dp.include_router(payouts.router)
    dp.include_router(auth.router)
    dp.include_router(moderator.router)

    print("✅ Бот запущен!")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass
