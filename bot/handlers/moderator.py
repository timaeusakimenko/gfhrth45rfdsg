from aiogram import Router, F
from aiogram.types import Message, ReplyKeyboardRemove
from sqlalchemy.ext.asyncio import AsyncSession
from bot.infrastructure.database import requests as repo
from bot.keyboards.reply import get_main_menu
from bot.infrastructure.database.models import UserRole

router = Router()

@router.message(F.text == "👤 Профиль")
async def show_profile(message: Message, session: AsyncSession):
    user = await repo.upsert_user(session, message.from_user.id, message.from_user.full_name, message.from_user.username)
    
    # 1. Определяем актуальную роль
    current_role = user.role
    if not user.is_active:
        current_role = UserRole.USER
        
    # 2. История выплат
    payouts = await repo.get_my_payouts(session, message.from_user.id)
    history_text = ""
    if payouts:
        for p in payouts:
            status = "✅" if p.status.value == "completed" else "⏳"
            curr = p.chosen_currency.upper() if p.chosen_currency else "?"
            val = p.amount_amz if p.chosen_currency == "amz" else p.amount_virt
            history_text += f"{status} {val} {curr} ({p.created_at.strftime('%d.%m')})\n"
    else:
        history_text = "<i>История пуста...</i>"

    # 3. Отправляем ответ С ОБНОВЛЕНИЕМ КЛАВИАТУРЫ
    # Если юзер был снят, get_main_menu(UserRole.USER) вернет простую клавиатуру
    await message.answer(
        f"👤 <b>ЛИЧНЫЙ КАБИНЕТ</b>\n"
        f"➖➖➖➖➖➖➖➖\n"
        f"📛 <b>Имя:</b> {user.full_name}\n"
        f"🛡 <b>Роль:</b> {current_role.value.upper()}\n"
        f"🌍 <b>Сервер:</b> {user.default_server or 'Не выбран'}\n\n"
        f"💰 <b>История выплат:</b>\n{history_text}",
        parse_mode="HTML",
        reply_markup=get_main_menu(current_role) # <--- Ключевой момент
    )
