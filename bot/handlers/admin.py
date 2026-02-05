import random
import string
import math
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from sqlalchemy.ext.asyncio import AsyncSession

from bot.filters.role import IsCurator
from bot.infrastructure.database import requests as repo
from bot.infrastructure.database.models import UserRole, AccessCode, PayoutStatus
from bot.callbacks.manage import ManageCallback, PayoutNavCallback, HistoryCallback
from bot.callbacks.payout import PayoutCallback
from bot.keyboards.reply import get_main_menu

router = Router()


class AdminSG(StatesGroup):
    waiting_nick = State()
    waiting_warn_reason = State()
    waiting_broadcast = State()
    waiting_dm = State()
    waiting_kick_reason = State()


# =================================================
# 🎨 РЕНДЕР СТРАНИЦ (Вспомогательные функции)
# =================================================

async def render_payouts_page(session: AsyncSession, page: int):
    PAGE_SIZE = 5
    total = await repo.count_payouts(session)
    pages = math.ceil(total / PAGE_SIZE) or 1
    if page > pages: page = pages
    if page < 1: page = 1

    payouts = await repo.get_payouts_paginated(session, page, PAGE_SIZE)
    kb = []

    for p in payouts:
        icon = {"waiting_user": "⏳", "waiting_curator": "🔥", "completed": "✅", "rejected": "❌"}.get(p.status.value, "?")
        user = p.user.custom_nickname or p.user.full_name
        amt = p.amount_amz if p.chosen_currency == "amz" else p.amount_virt
        curr = "AMZ" if p.chosen_currency == "amz" else "VIRT"

        # Кнопка: 🔥 #12 | 100 AMZ | Nickname
        text = f"{icon} #{p.id} | {amt} {curr} | {user}"
        kb.append([InlineKeyboardButton(text=text, callback_data=PayoutNavCallback(action="open", page=page,
                                                                                   payout_id=p.id).pack())])

    nav = []
    if page > 1: nav.append(
        InlineKeyboardButton(text="⬅️", callback_data=PayoutNavCallback(action="prev", page=page).pack()))
    nav.append(InlineKeyboardButton(text=f"📄 {page}/{pages}", callback_data="ignore"))
    if page < pages: nav.append(
        InlineKeyboardButton(text="➡️", callback_data=PayoutNavCallback(action="next", page=page).pack()))
    kb.append(nav)

    return InlineKeyboardMarkup(inline_keyboard=kb), total


async def render_history_page(session: AsyncSession, page: int):
    PAGE_SIZE = 5
    total = await repo.count_mod_logs(session)
    pages = math.ceil(total / PAGE_SIZE) or 1
    if page > pages: page = pages
    if page < 1: page = 1

    logs = await repo.get_mod_logs_paginated(session, page, PAGE_SIZE)
    kb = []

    for l in logs:
        # Кнопка: 🚫 Nickname (01.01)
        text = f"🚫 {l.target_name} ({l.removed_at.strftime('%d.%m')})"
        kb.append([InlineKeyboardButton(text=text,
                                        callback_data=HistoryCallback(action="open", page=page, log_id=l.id).pack())])

    nav = []
    if page > 1: nav.append(
        InlineKeyboardButton(text="⬅️", callback_data=HistoryCallback(action="prev", page=page).pack()))
    nav.append(InlineKeyboardButton(text=f"📂 {page}/{pages}", callback_data="ignore"))
    if page < pages: nav.append(
        InlineKeyboardButton(text="➡️", callback_data=HistoryCallback(action="next", page=page).pack()))
    kb.append(nav)

    return InlineKeyboardMarkup(inline_keyboard=kb), total


# =================================================
# 💰 УПРАВЛЕНИЕ ВЫПЛАТАМИ
# =================================================

@router.message(F.text == "💰 Все выплаты", IsCurator())
async def show_all_payouts(message: Message, session: AsyncSession):
    kb, total = await render_payouts_page(session, 1)
    if total == 0:
        await message.answer("📂 <b>Лента выплат пуста.</b>", parse_mode="HTML")
    else:
        await message.answer(f"📊 <b>ЦЕНТР ВЫПЛАТ</b>\nВсего заявок: {total}", reply_markup=kb, parse_mode="HTML")


@router.callback_query(PayoutNavCallback.filter(F.action.in_({"prev", "next"})), IsCurator())
async def pag_pay(call: CallbackQuery, callback_data: PayoutNavCallback, session: AsyncSession):
    pg = callback_data.page - 1 if callback_data.action == "prev" else callback_data.page + 1
    kb, total = await render_payouts_page(session, pg)
    await call.message.edit_text(f"📊 <b>ЦЕНТР ВЫПЛАТ</b>\nВсего заявок: {total}", reply_markup=kb, parse_mode="HTML")


@router.callback_query(PayoutNavCallback.filter(F.action == "open"), IsCurator())
async def open_pay(call: CallbackQuery, callback_data: PayoutNavCallback, session: AsyncSession):
    p = await repo.get_payout(session, callback_data.payout_id)
    if not p:
        await call.answer("Заявка не найдена.")
        return

    nick = p.user.custom_nickname or p.user.full_name
    currency = p.chosen_currency.upper() if p.chosen_currency else "?"
    amount = p.amount_amz if p.chosen_currency == "amz" else p.amount_virt
    status_text = {
        "waiting_user": "⏳ Ожидает выбора валюты",
        "waiting_curator": "🔥 <b>ТРЕБУЕТ ВЫДАЧИ</b>",
        "completed": "✅ Выплачено",
        "rejected": "❌ Отказано"
    }.get(p.status.value, p.status.value)

    info = (
        f"💳 <b>ЗАЯВКА #{p.id}</b>\n"
        f"➖➖➖➖➖➖➖➖\n"
        f"👤 <b>Сотрудник:</b> {nick}\n"
        f"💰 <b>Сумма:</b> {amount} {currency}\n"
        f"🌍 <b>Сервер:</b> {p.chosen_server or '...'}\n"
        f"📊 <b>Статус:</b> {status_text}\n"
        f"💬 <b>Комментарий:</b> {p.curator_comment or 'Нет'}\n"
        f"📅 <b>Дата:</b> {p.created_at.strftime('%d.%m.%Y %H:%M')}"
    )

    btns = []
    if p.status == PayoutStatus.WAITING_CURATOR:
        btns.append([
            InlineKeyboardButton(text="✅ ВЫДАТЬ", callback_data=PayoutCallback(action="approve", id=p.id).pack()),
            InlineKeyboardButton(text="🚫 ОТКАЗАТЬ", callback_data=PayoutCallback(action="reject", id=p.id).pack())
        ])
    btns.append([InlineKeyboardButton(text="🔙 Назад к списку",
                                      callback_data=PayoutNavCallback(action="prev", page=callback_data.page).pack())])

    await call.message.edit_text(info, reply_markup=InlineKeyboardMarkup(inline_keyboard=btns), parse_mode="HTML")


# =================================================
# 📜 ИСТОРИЯ (АРХИВ ПЕРСОНАЛА)
# =================================================

@router.message(F.text == "📜 История персонала", IsCurator())
async def show_hist(message: Message, session: AsyncSession):
    kb, total = await render_history_page(session, 1)
    if total == 0:
        await message.answer("📂 <b>Архив пуст.</b>", parse_mode="HTML")
    else:
        await message.answer(f"📜 <b>АРХИВ УВОЛЬНЕНИЙ ({total})</b>", reply_markup=kb, parse_mode="HTML")


@router.callback_query(HistoryCallback.filter(F.action.in_({"prev", "next"})), IsCurator())
async def pag_hist(call: CallbackQuery, callback_data: HistoryCallback, session: AsyncSession):
    pg = callback_data.page - 1 if callback_data.action == "prev" else callback_data.page + 1
    kb, total = await render_history_page(session, pg)
    await call.message.edit_text(f"📜 <b>АРХИВ УВОЛЬНЕНИЙ ({total})</b>", reply_markup=kb, parse_mode="HTML")


@router.callback_query(HistoryCallback.filter(F.action == "open"), IsCurator())
async def open_hist(call: CallbackQuery, callback_data: HistoryCallback, session: AsyncSession):
    l = await repo.get_mod_log_by_id(session, callback_data.log_id)
    if not l: return

    info = (
        f"📂 <b>ДОСЬЕ №{l.id}</b>\n"
        f"➖➖➖➖➖➖➖➖\n"
        f"👤 <b>Сотрудник:</b> {l.target_name}\n"
        f"📅 <b>Дата снятия:</b> {l.removed_at.strftime('%d.%m.%Y %H:%M')}\n"
        f"👮 <b>Кем снят:</b> {l.curator_name}\n"
        f"📝 <b>Причина:</b>\n"
        f"<i>{l.reason}</i>"
    )

    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 Назад",
                                                                     callback_data=HistoryCallback(action="prev",
                                                                                                   page=callback_data.page).pack())]])
    await call.message.edit_text(info, reply_markup=kb, parse_mode="HTML")


# =================================================
# 👥 УПРАВЛЕНИЕ ПЕРСОНАЛОМ (СПИСОК)
# =================================================

@router.message(F.text == "👥 Список модераторов", IsCurator())
async def list_mods(message: Message, session: AsyncSession):
    mods = await repo.get_active_moderators(session)
    if not mods:
        await message.answer("📂 <b>Список пуст.</b>", parse_mode="HTML")
        return

    kb = []
    for u in mods:
        warns = f"⚠️{u.warnings} | " if u.warnings > 0 else ""
        text = f"{warns}{u.custom_nickname or u.full_name}"
        kb.append([InlineKeyboardButton(text=text, callback_data=ManageCallback(action="open", user_id=u.id).pack())])

    await message.answer("👥 <b>АКТИВНЫЙ СОСТАВ КОМАНДЫ</b>\nВыберите сотрудника:",
                         reply_markup=InlineKeyboardMarkup(inline_keyboard=kb), parse_mode="HTML")


@router.callback_query(ManageCallback.filter(F.action == "open"), IsCurator())
async def man_user(call: CallbackQuery, callback_data: ManageCallback, session: AsyncSession):
    u = await repo.get_user_by_id(session, callback_data.user_id)
    if not u or not u.is_active:
        await call.message.edit_text("❌ Сотрудник не найден или уже снят.")
        return

    info = (
        f"👤 <b>УПРАВЛЕНИЕ СОТРУДНИКОМ</b>\n"
        f"➖➖➖➖➖➖➖➖\n"
        f"📛 <b>Имя:</b> {u.full_name}\n"
        f"🏷 <b>Никнейм:</b> {u.custom_nickname or 'Не установлен'}\n"
        f"🛡 <b>Роль:</b> {u.role.value.upper()}\n"
        f"⚠️ <b>Выговоры:</b> {u.warnings}/3\n"
        f"🔗 <b>Link:</b> @{u.username}"
    )

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✉️ Написать ЛС", callback_data=ManageCallback(action="dm", user_id=u.id).pack())],
        [
            InlineKeyboardButton(text="➕ Выговор", callback_data=ManageCallback(action="warn", user_id=u.id).pack()),
            InlineKeyboardButton(text="➖ Снять выг.",
                                 callback_data=ManageCallback(action="unwarn", user_id=u.id).pack())
        ],
        [InlineKeyboardButton(text="✏️ Сменить Ник",
                              callback_data=ManageCallback(action="set_nick", user_id=u.id).pack())],
        [InlineKeyboardButton(text="🛑 СНЯТЬ С ДОЛЖНОСТИ",
                              callback_data=ManageCallback(action="kick", user_id=u.id).pack())],
        [InlineKeyboardButton(text="🔙 К списку", callback_data="back_to_list")]
    ])
    await call.message.edit_text(info, reply_markup=kb, parse_mode="HTML")


# =================================================
# 🚫 Снятие (KICK LOGIC)
# =================================================

@router.callback_query(ManageCallback.filter(F.action == "kick"), IsCurator())
async def start_kick(call: CallbackQuery, callback_data: ManageCallback, state: FSMContext):
    await state.set_state(AdminSG.waiting_kick_reason)
    await state.update_data(target_user_id=callback_data.user_id)
    await call.message.edit_text(
        "🚫 <b>ПРОЦЕДУРА Снятия</b>\n"
        "➖➖➖➖➖➖➖➖\n"
        "Пожалуйста, укажите причину снятия модератора.\n"
        "<i>Этот текст будет сохранен в архиве и отправлен пользователю.</i>",
        parse_mode="HTML"
    )


@router.message(AdminSG.waiting_kick_reason, IsCurator())
async def finish_kick(message: Message, state: FSMContext, session: AsyncSession, bot: Bot):
    data = await state.get_data()
    uid = data['target_user_id']
    reason = message.text
    target = await repo.get_user_by_id(session, uid)

    # 1. Лог и Бан
    await repo.add_mod_log(session, target, message.from_user.full_name, reason)
    await repo.ban_user(session, uid)

    # 2. Уведомление с ОБНОВЛЕНИЕМ КЛАВИАТУРЫ
    try:
        await bot.send_message(
            target.telegram_id,
            f"⛔️ <b>УВЕДОМЛЕНИЕ О СНЯТИИ</b>\n"
            f"➖➖➖➖➖➖➖➖\n"
            f"Вы были сняты с должности.\n\n"
            f"📝 <b>Причина:</b> <i>{reason}</i>\n"
            f"🤝 Спасибо за время, уделенное проекту.",
            reply_markup=get_main_menu(UserRole.USER),  # Сброс кнопок
            parse_mode="HTML"
        )
    except:
        pass

    await message.answer(f"✅ Модератор <b>{target.full_name}</b> снят.\nЗапись добавлена в Архив.", parse_mode="HTML")
    await state.clear()


# =================================================
# 🔑 ГЕНЕРАЦИЯ КОДОВ
# =================================================

@router.message(F.text == "🔑 Создать код", IsCurator())
async def code_m(message: Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="👮 Модератор", callback_data="newcode_moderator"),
            InlineKeyboardButton(text="👨‍✈️ Куратор", callback_data="newcode_curator")
        ],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel_action")]
    ])
    await message.answer("🔑 <b>ГЕНЕРАЦИЯ ДОСТУПА</b>\nВыберите уровень прав для нового кода:", reply_markup=kb,
                         parse_mode="HTML")


@router.callback_query(F.data.startswith("newcode_"), IsCurator())
async def code_g(call: CallbackQuery, session: AsyncSession):
    r = UserRole.MODERATOR if "moderator" in call.data else UserRole.CURATOR
    c = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
    # Делаем код красивым: ABCD-1234
    c_fmt = f"{c[:4]}-{c[4:]}"

    session.add(AccessCode(code=c_fmt, role_to_give=r))
    await session.commit()

    await call.message.edit_text(
        f"✅ <b>КОД УСПЕШНО СОЗДАН</b>\n"
        f"➖➖➖➖➖➖➖➖\n"
        f"🔑 Код: <code>{c_fmt}</code>\n"
        f"🛡 Роль: <b>{r.value.upper()}</b>\n"
        f"➖➖➖➖➖➖➖➖\n"
        f"<i>Нажмите на код, чтобы скопировать.</i>",
        parse_mode="HTML"
    )


@router.callback_query(F.data == "cancel_action")
async def cancel(call: CallbackQuery): await call.message.delete()


# =================================================
# 📢 УВЕДОМЛЕНИЯ И РАССЫЛКИ
# =================================================

@router.message(F.text == "📢 Уведомления", IsCurator())
async def notif(message: Message):
    kb = InlineKeyboardMarkup(
        inline_keyboard=[[InlineKeyboardButton(text="📣 Начать общую рассылку", callback_data="start_broadcast")]])
    await message.answer(
        "📢 <b>ЦЕНТР РАССЫЛОК</b>\n"
        "Нажмите кнопку ниже, чтобы отправить сообщение всем сотрудникам.",
        reply_markup=kb, parse_mode="HTML"
    )


@router.callback_query(F.data == "start_broadcast")
async def br_start(call: CallbackQuery, state: FSMContext):
    await call.message.edit_text("📝 <b>ВВЕДИТЕ ТЕКСТ РАССЫЛКИ:</b>", parse_mode="HTML")
    await state.set_state(AdminSG.waiting_broadcast)


@router.message(AdminSG.waiting_broadcast)
async def br_fin(message: Message, state: FSMContext, session: AsyncSession, bot: Bot):
    u = await repo.get_all_users_for_broadcast(session)
    count = 0
    text = (
        f"📢 <b>ОБЪЯВЛЕНИЕ ОТ КУРАТОРА</b>\n"
        f"➖➖➖➖➖➖➖➖\n\n"
        f"{message.text}\n\n"
        f"➖➖➖➖➖➖➖➖"
    )

    for x in u:
        if x.id != message.from_user.id:
            try:
                await bot.send_message(x.telegram_id, text, parse_mode="HTML")
                count += 1
            except:
                pass

    await message.answer(f"✅ Рассылка завершена.\n📨 Доставлено: {count} сотрудникам.")
    await state.clear()


# =================================================
# ✏️ ИЗМЕНЕНИЕ ДАННЫХ И ВЫГОВОРЫ
# =================================================

@router.callback_query(ManageCallback.filter(F.action == "set_nick"), IsCurator())
async def sn_s(call: CallbackQuery, callback_data: ManageCallback, state: FSMContext):
    await state.set_state(AdminSG.waiting_nick)
    await state.update_data(target_user_id=callback_data.user_id)
    await call.message.edit_text("✍️ <b>ВВЕДИТЕ НОВЫЙ НИКНЕЙМ:</b>", parse_mode="HTML")


@router.message(AdminSG.waiting_nick)
async def sn_f(message: Message, state: FSMContext, session: AsyncSession):
    data = await state.get_data()
    await repo.set_nickname(session, data['target_user_id'], message.text)
    await message.answer(f"✅ Никнейм изменен на <b>{message.text}</b>", parse_mode="HTML")
    await state.clear()


@router.callback_query(ManageCallback.filter(F.action == "warn"), IsCurator())
async def w_s(call: CallbackQuery, callback_data: ManageCallback, state: FSMContext):
    await state.set_state(AdminSG.waiting_warn_reason)
    await state.update_data(target_user_id=callback_data.user_id)
    await call.message.edit_text("⚠️ <b>УКАЖИТЕ ПРИЧИНУ ВЫГОВОРА:</b>", parse_mode="HTML")


@router.message(AdminSG.waiting_warn_reason)
async def w_f(message: Message, state: FSMContext, session: AsyncSession, bot: Bot):
    data = await state.get_data()
    uid = data['target_user_id']
    new_warns = await repo.update_warnings(session, uid, 1)
    t = await repo.get_user_by_id(session, uid)

    # Уведомление юзеру
    try:
        await bot.send_message(
            t.telegram_id,
            f"⚠️ <b>ВАМ ВЫДАН ВЫГОВОР</b>\n"
            f"Причина: <i>{message.text}</i>\n"
            f"Всего выговоров: {new_warns}/3",
            parse_mode="HTML"
        )
    except:
        pass

    await message.answer("✅ Выговор выдан и записан.", parse_mode="HTML")
    await state.clear()


@router.callback_query(ManageCallback.filter(F.action == "unwarn"), IsCurator())
async def uw(call: CallbackQuery, callback_data: ManageCallback, session: AsyncSession):
    await repo.update_warnings(session, callback_data.user_id, -1)
    await call.answer("✅ Выговор снят", show_alert=True)
    # Обновляем карточку
    await man_user(call, ManageCallback(action="open", user_id=callback_data.user_id), session)


@router.callback_query(ManageCallback.filter(F.action == "dm"), IsCurator())
async def dm_s(call: CallbackQuery, callback_data: ManageCallback, state: FSMContext):
    await state.set_state(AdminSG.waiting_dm)
    await state.update_data(target_user_id=callback_data.user_id)
    await call.message.edit_text("✉️ <b>ВВЕДИТЕ ТЕКСТ ЛИЧНОГО СООБЩЕНИЯ:</b>", parse_mode="HTML")


@router.message(AdminSG.waiting_dm)
async def dm_f(message: Message, state: FSMContext, session: AsyncSession, bot: Bot):
    data = await state.get_data()
    u = await repo.get_user_by_id(session, data['target_user_id'])

    msg_text = (
        f"📨 <b>ЛИЧНОЕ СООБЩЕНИЕ ОТ КУРАТОРА</b>\n"
        f"➖➖➖➖➖➖➖➖\n\n"
        f"{message.text}"
    )

    try:
        await bot.send_message(u.telegram_id, msg_text, parse_mode="HTML")
        await message.answer("✅ Сообщение успешно отправлено.")
    except:
        await message.answer("❌ Ошибка отправки (бот заблокирован).")

    await state.clear()


@router.callback_query(F.data == "back_to_list")
async def back(call: CallbackQuery, session: AsyncSession):
    await call.message.delete()
    await list_mods(call.message, session)