from typing import Optional
from datetime import datetime
import enum
from sqlalchemy import BigInteger, String, ForeignKey, DateTime, Enum, Integer, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship, DeclarativeBase
from sqlalchemy.ext.asyncio import AsyncAttrs

class Base(AsyncAttrs, DeclarativeBase):
    pass

class UserRole(enum.Enum):
    USER = "user"
    MODERATOR = "moderator"
    CURATOR = "curator"

class PayoutStatus(enum.Enum):
    WAITING_USER = "waiting_user"
    WAITING_CURATOR = "waiting_curator"
    COMPLETED = "completed"
    REJECTED = "rejected"

class User(Base):
    __tablename__ = 'users'

    id: Mapped[int] = mapped_column(primary_key=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True)
    username: Mapped[Optional[str]] = mapped_column(String(32))
    full_name: Mapped[str] = mapped_column(String(255))
    
    custom_nickname: Mapped[Optional[str]] = mapped_column(String(50))
    warnings: Mapped[int] = mapped_column(default=0)
    is_active: Mapped[bool] = mapped_column(default=True)

    role: Mapped[UserRole] = mapped_column(Enum(UserRole), default=UserRole.USER)
    default_server: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    registered_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)

    payouts = relationship("Payout", back_populates="user")

class AccessCode(Base):
    __tablename__ = 'access_codes'
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    role_to_give: Mapped[UserRole] = mapped_column(Enum(UserRole))
    is_used: Mapped[bool] = mapped_column(default=False)
    used_by_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)

class Payout(Base):
    __tablename__ = 'payouts'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    
    amount_amz: Mapped[int] = mapped_column(Integer)
    amount_virt: Mapped[int] = mapped_column(Integer)
    
    chosen_currency: Mapped[Optional[str]] = mapped_column(String(10))
    chosen_server: Mapped[Optional[str]] = mapped_column(String(50))
    
    curator_comment: Mapped[Optional[str]] = mapped_column(String(255))
    status: Mapped[PayoutStatus] = mapped_column(Enum(PayoutStatus), default=PayoutStatus.WAITING_USER)
    
    created_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)

    user = relationship("User", back_populates="payouts")

# --- НОВАЯ ТАБЛИЦА ИСТОРИИ ---
class ModeratorLog(Base):
    __tablename__ = 'moderator_logs'
    
    id: Mapped[int] = mapped_column(primary_key=True)
    
    target_name: Mapped[str] = mapped_column(String(255))      # Имя/Ник модератора
    target_telegram_id: Mapped[int] = mapped_column(BigInteger)
    
    action: Mapped[str] = mapped_column(String(50))            # "KICK", "LEAVE" и т.д.
    reason: Mapped[str] = mapped_column(String(255))           # Причина снятия
    
    curator_name: Mapped[str] = mapped_column(String(255))     # Кто снял
    
    appointed_at: Mapped[datetime] = mapped_column(DateTime, nullable=True) # Дата назначения (берем из registered_at)
    removed_at: Mapped[datetime] = mapped_column(default=datetime.utcnow)   # Дата снятия
