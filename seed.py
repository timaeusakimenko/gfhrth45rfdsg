import asyncio
from bot.infrastructure.database.engine import session_maker
from bot.infrastructure.database.models import AccessCode, UserRole

async def create_first_code():
    async with session_maker() as session:
        # Создаем код ADMIN123
        try:
            code = AccessCode(code="ADMIN123", role_to_give=UserRole.CURATOR)
            session.add(code)
            await session.commit()
            print("✅ Код 'ADMIN123' создан! Введи его в боте.")
        except:
            print("⚠️ Код уже существует.")

if __name__ == "__main__":
    asyncio.run(create_first_code())
