from typing import Optional, List
from datetime import datetime
from sqlalchemy import select, update, desc, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload
from bot.infrastructure.database.models import User, Payout, AccessCode, UserRole, PayoutStatus, ModeratorLog

# --- USER ---
async def upsert_user(session: AsyncSession, telegram_id: int, full_name: str, username: str = None) -> User:
    stmt = select(User).where(User.telegram_id == telegram_id)
    result = await session.execute(stmt)
    user = result.scalar_one_or_none()
    if user:
        user.full_name = full_name
        user.username = username
    else:
        user = User(telegram_id=telegram_id, full_name=full_name, username=username)
        session.add(user)
    await session.commit()
    return user

async def get_user_by_id(session: AsyncSession, user_id: int) -> Optional[User]:
    return await session.get(User, user_id)

async def get_user_by_username(session: AsyncSession, username: str) -> Optional[User]:
    clean_username = username.lstrip("@")
    stmt = select(User).where(User.username == clean_username)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()

async def get_user_role(session: AsyncSession, telegram_id: int) -> UserRole:
    stmt = select(User).where(User.telegram_id == telegram_id)
    result = await session.execute(stmt)
    user = result.scalar_one_or_none()
    if user and user.is_active:
        return user.role
    return UserRole.USER

async def get_active_moderators(session: AsyncSession) -> List[User]:
    stmt = select(User).where(
        User.role.in_([UserRole.MODERATOR, UserRole.CURATOR]),
        User.is_active == True
    ).order_by(User.id)
    result = await session.execute(stmt)
    return result.scalars().all()

async def get_all_users_for_broadcast(session: AsyncSession) -> List[User]:
    stmt = select(User).where(User.is_active == True)
    result = await session.execute(stmt)
    return result.scalars().all()

# --- ADMIN ACTIONS ---
async def update_warnings(session: AsyncSession, user_id: int, delta: int):
    stmt = select(User).where(User.id == user_id)
    result = await session.execute(stmt)
    user = result.scalar_one()
    new_val = user.warnings + delta
    if new_val < 0: new_val = 0
    user.warnings = new_val
    await session.commit()
    return user.warnings

async def set_nickname(session: AsyncSession, user_id: int, nickname: str):
    stmt = update(User).where(User.id == user_id).values(custom_nickname=nickname)
    await session.execute(stmt)
    await session.commit()

async def ban_user(session: AsyncSession, user_id: int):
    stmt = update(User).where(User.id == user_id).values(role=UserRole.USER, is_active=False)
    await session.execute(stmt)
    await session.commit()

# --- MODERATOR LOGS (HISTORY) ---
async def add_mod_log(session: AsyncSession, target: User, curator_name: str, reason: str):
    log = ModeratorLog(
        target_name=target.custom_nickname or target.full_name,
        target_telegram_id=target.telegram_id,
        action="KICK",
        reason=reason,
        curator_name=curator_name,
        appointed_at=target.registered_at
    )
    session.add(log)
    await session.commit()

async def count_mod_logs(session: AsyncSession) -> int:
    stmt = select(func.count(ModeratorLog.id))
    result = await session.execute(stmt)
    return result.scalar()

async def get_mod_logs_paginated(session: AsyncSession, page: int, page_size: int):
    offset = (page - 1) * page_size
    stmt = select(ModeratorLog).order_by(desc(ModeratorLog.removed_at)).limit(page_size).offset(offset)
    result = await session.execute(stmt)
    return result.scalars().all()

async def get_mod_log_by_id(session: AsyncSession, log_id: int) -> Optional[ModeratorLog]:
    return await session.get(ModeratorLog, log_id)

# --- ACCESS CODES ---
async def check_access_code(session: AsyncSession, code: str) -> Optional[AccessCode]:
    stmt = select(AccessCode).where(AccessCode.code == code, AccessCode.is_used == False)
    result = await session.execute(stmt)
    return result.scalar_one_or_none()

async def mark_code_used(session: AsyncSession, code_id: int, user_id: int):
    stmt = update(AccessCode).where(AccessCode.id == code_id).values(is_used=True, used_by_id=user_id)
    await session.execute(stmt)
    await session.commit()

async def update_user_role(session: AsyncSession, telegram_id: int, role: UserRole):
    stmt = update(User).where(User.telegram_id == telegram_id).values(role=role, is_active=True)
    await session.execute(stmt)
    await session.commit()

# --- PAYOUTS ---
async def create_payout_offer(session: AsyncSession, user_id: int, amz: int, virt: int) -> Payout:
    payout = Payout(user_id=user_id, amount_amz=amz, amount_virt=virt, status=PayoutStatus.WAITING_USER)
    session.add(payout)
    await session.commit()
    await session.refresh(payout)
    stmt = select(Payout).where(Payout.id == payout.id).options(selectinload(Payout.user))
    result = await session.execute(stmt)
    return result.scalar_one()

async def get_payout(session: AsyncSession, payout_id: int) -> Optional[Payout]:
    stmt = select(Payout).where(Payout.id == payout_id).options(selectinload(Payout.user))
    result = await session.execute(stmt)
    return result.scalar_one_or_none()

async def update_payout_choice(session: AsyncSession, payout_id: int, currency: str = None, server: str = None):
    stmt = update(Payout).where(Payout.id == payout_id).values(chosen_currency=currency, chosen_server=server)
    await session.execute(stmt)
    await session.commit()

async def set_payout_status(session: AsyncSession, payout_id: int, status: PayoutStatus, comment: str = None):
    stmt = update(Payout).where(Payout.id == payout_id).values(status=status, curator_comment=comment)
    await session.execute(stmt)
    await session.commit()

async def get_my_payouts(session: AsyncSession, telegram_id: int):
    stmt = select(Payout).join(User).where(User.telegram_id == telegram_id).order_by(desc(Payout.created_at)).limit(10)
    result = await session.execute(stmt)
    return result.scalars().all()

async def count_payouts(session: AsyncSession) -> int:
    stmt = select(func.count(Payout.id))
    result = await session.execute(stmt)
    return result.scalar()

async def get_payouts_paginated(session: AsyncSession, page: int, page_size: int):
    offset = (page - 1) * page_size
    stmt = (
        select(Payout)
        .options(selectinload(Payout.user))
        .order_by(desc(Payout.created_at))
        .limit(page_size)
        .offset(offset)
    )
    result = await session.execute(stmt)
    return result.scalars().all()
