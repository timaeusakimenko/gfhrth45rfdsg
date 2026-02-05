from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup  
from sqlalchemy.ext.asyncio import AsyncSession

from bot.callbacks.payout import PayoutCallback
from bot.infrastructure.database import requests as repo
from bot.infrastructure.database.models import UserRole, PayoutStatus
from bot.const import DEFAULT_SERVER
from bot.config import config
from bot.filters.role import IsCurator

router = Router()

class PayoutSG(StatesGroup):
    waiting_data = State()
    waiting_for_comment = State()
    waiting_for_reject_reason = State()

@router.message(F.text == "💸 Создать выплату", IsCurator())
async def ask_payout_data(message: Message, state: FSMContext):
    await message.answer(
        "💸 <b>НОВАЯ ВЫПЛАТА</b>\n"
        "Введите данные: <code>@username 100 500000</code>",
        parse_mode="HTML"
    )
    await state.set_state(PayoutSG.waiting_data)

@router.message(PayoutSG.waiting_data, IsCurator())
async def process_payout_input(message: Message, state: FSMContext, session: AsyncSession, bot: Bot):
    try:
        args = message.text.split()
        if len(args) != 3: raise ValueError
        
        username, amz_str, virt_str = args
        
        # 1. Ищем юзера
        target_user = await repo.get_user_by_username(session, username)
        if not target_user:
            await message.answer("❌ Юзер не найден. Пусть нажмет /start.")
            return

        # --- НОВАЯ ПРОВЕРКА: НЕЛЬЗЯ ПЛАТИТЬ ОБЫЧНЫМ ЮЗЕРАМ ---
        if target_user.role == UserRole.USER or not target_user.is_active:
             await message.answer(
                 f"❌ <b>Ошибка!</b>\n"
                 f"Пользователь {target_user.full_name} не является сотрудником.\n"
                 f"Сначала выдайте ему код доступа.",
                 parse_mode="HTML"
             )
             return
        # -----------------------------------------------------

        if not amz_str.isdigit() or not virt_str.isdigit():
             await message.answer("❌ Суммы должны быть числами.")
             return

        payout = await repo.create_payout_offer(session, target_user.id, int(amz_str), int(virt_str))
        
        kb = InlineKeyboardMarkup(inline_keyboard=[[
            InlineKeyboardButton(text=f"💎 {amz_str} AMZ", callback_data=PayoutCallback(action="curr", id=payout.id, value="amz").pack()),
            InlineKeyboardButton(text=f"💵 {virt_str} Вирт", callback_data=PayoutCallback(action="curr", id=payout.id, value="virt").pack())
        ]])
        
        try:
            await bot.send_message(target_user.telegram_id, f"🎁 <b>ВАМ ПРЕМИЯ!</b>\nКуратор: {message.from_user.full_name}\nВыберите валюту:", reply_markup=kb, parse_mode="HTML")
            await message.answer(f"✅ Отправлено сотруднику {target_user.full_name}.", parse_mode="HTML")
        except:
            await message.answer(f"❌ Ошибка доставки (бот заблокирован).", parse_mode="HTML")

        await state.clear()
    except ValueError:
        await message.answer("⚠️ Неверный формат. Попробуйте: @username 100 50000")

# ... (Остальной код колбэков остается без изменений, я его сократил для удобства вставки, но логика update_payout_choice и т.д. должна быть тут)
# Чтобы не ломать файл, я добавлю оставшиеся функции ниже. Если ты копируешь файл целиком - это важно.

@router.callback_query(PayoutCallback.filter(F.action == "curr"))
async def on_currency_chosen(call: CallbackQuery, callback_data: PayoutCallback, session: AsyncSession, bot: Bot):
    await repo.update_payout_choice(session, callback_data.id, currency=callback_data.value, server=DEFAULT_SERVER)
    await repo.set_payout_status(session, callback_data.id, PayoutStatus.WAITING_CURATOR)
    
    payout = await repo.get_payout(session, callback_data.id)
    user_display = payout.user.custom_nickname or payout.user.full_name
    curr_name = "AMZ" if callback_data.value == "amz" else "Virt"
    
    msg = (f"🔔 <b>ВЫДАЧА #{payout.id}</b>\n👤: {user_display}\n💰: {payout.amount_amz if callback_data.value=='amz' else payout.amount_virt} {curr_name}\n🌍: {DEFAULT_SERVER}")
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="✅ ВЫДАТЬ", callback_data=PayoutCallback(action="approve", id=payout.id).pack())],[InlineKeyboardButton(text="🚫 ОТКАЗАТЬ", callback_data=PayoutCallback(action="reject", id=payout.id).pack())]])
    
    await call.message.edit_text(f"✅ Выбрано: {curr_name}. Запрос отправлен.")
    for admin_id in config.ADMIN_IDS:
        try: await bot.send_message(admin_id, msg, reply_markup=kb, parse_mode="HTML")
        except: pass

@router.callback_query(PayoutCallback.filter(F.action == "approve"))
async def approve_start(call: CallbackQuery, callback_data: PayoutCallback, state: FSMContext, session: AsyncSession):
    payout = await repo.get_payout(session, callback_data.id)
    if payout.status != PayoutStatus.WAITING_CURATOR: return
    await state.set_state(PayoutSG.waiting_for_comment)
    await state.update_data(payout_id=callback_data.id)
    await call.message.answer("✍️ Комментарий к выдаче:")
    await call.answer()

@router.message(PayoutSG.waiting_for_comment)
async def approve_finish(message: Message, state: FSMContext, session: AsyncSession, bot: Bot):
    data = await state.get_data()
    await repo.set_payout_status(session, data['payout_id'], PayoutStatus.COMPLETED, message.text)
    payout = await repo.get_payout(session, data['payout_id'])
    try: await bot.send_message(payout.user.telegram_id, f"✅ <b>ВЫПЛАТА ПОЛУЧЕНА!</b>\n💬 {message.text}", parse_mode="HTML")
    except: pass
    await message.answer("✅ Закрыто.")
    await state.clear()

@router.callback_query(PayoutCallback.filter(F.action == "reject"))
async def reject_start(call: CallbackQuery, callback_data: PayoutCallback, state: FSMContext, session: AsyncSession):
    payout = await repo.get_payout(session, callback_data.id)
    if payout.status != PayoutStatus.WAITING_CURATOR: return
    await state.set_state(PayoutSG.waiting_for_reject_reason)
    await state.update_data(payout_id=callback_data.id)
    await call.message.answer("🚫 Причина отказа:")
    await call.answer()

@router.message(PayoutSG.waiting_for_reject_reason)
async def reject_finish(message: Message, state: FSMContext, session: AsyncSession, bot: Bot):
    data = await state.get_data()
    await repo.set_payout_status(session, data['payout_id'], PayoutStatus.REJECTED, message.text)
    payout = await repo.get_payout(session, data['payout_id'])
    try: await bot.send_message(payout.user.telegram_id, f"❌ <b>ОТКАЗАНО</b>\n📝 {message.text}", parse_mode="HTML")
    except: pass
    await message.answer("✅ Отклонено.")
    await state.clear()
