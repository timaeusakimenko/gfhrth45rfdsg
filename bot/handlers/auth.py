from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from sqlalchemy.ext.asyncio import AsyncSession

from bot.states.auth import AuthSG
from bot.infrastructure.database import requests as repo
from bot.infrastructure.database.models import UserRole
from bot.keyboards.reply import get_main_menu

router = Router()

@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext, session: AsyncSession, role: UserRole):
    await repo.upsert_user(session, message.from_user.id, message.from_user.full_name, message.from_user.username)

    if role != UserRole.USER:
        await message.answer(
            f"👋 <b>С возвращением, {message.from_user.full_name}!</b>\n"
            f"Ваш статус: <code>{role.value.upper()}</code>\n\n"
            f"👇 Используйте меню ниже для навигации.",
            reply_markup=get_main_menu(role),
            parse_mode="HTML"
        )
        return

    await message.answer("🔒 <b>Доступ ограничен.</b>\nВведите код приглашения, выданный куратором:", parse_mode="HTML")
    await state.set_state(AuthSG.waiting_for_code)

@router.message(AuthSG.waiting_for_code)
async def process_code(message: Message, state: FSMContext, session: AsyncSession):
    code = await repo.check_access_code(session, message.text.strip())
    if not code:
        await message.answer("❌ <b>Ошибка:</b> Неверный или использованный код.", parse_mode="HTML")
        return

    await state.update_data(role=code.role_to_give.value, code_id=code.id)
    
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✅ Я принимаю правила", callback_data="accept_rules")]])
    
    await message.answer(
        "📜 <b>Правила работы</b>\n\n"
        "Перед началом работы ознакомьтесь с регламентом:\n"
        "👉 <a href='https://telegra.ph/Pravila-moderacii-02-01'>Читать правила</a>",
        reply_markup=kb, 
        parse_mode="HTML"
    )
    await state.set_state(AuthSG.reading_rules)

@router.callback_query(AuthSG.reading_rules, F.data == "accept_rules")
async def rules_accepted(call: CallbackQuery, state: FSMContext, session: AsyncSession):
    data = await state.get_data()
    role_enum = UserRole(data['role'])
    
    await repo.mark_code_used(session, data['code_id'], call.from_user.id)
    await repo.update_user_role(session, call.from_user.id, role_enum)
    
    await state.clear()
    await call.message.delete()
    
    await call.message.answer(
        f"🎉 <b>Добро пожаловать в команду!</b>\n"
        f"Вам выданы права: <code>{role_enum.value.upper()}</code>",
        reply_markup=get_main_menu(role_enum),
        parse_mode="HTML"
    )
