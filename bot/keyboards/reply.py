from aiogram.types import ReplyKeyboardMarkup, KeyboardButton
from aiogram.utils.keyboard import ReplyKeyboardBuilder
from bot.infrastructure.database.models import UserRole

def get_main_menu(role: UserRole):
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text="👤 Профиль"))
    
    if role == UserRole.CURATOR:
        builder.row(KeyboardButton(text="💸 Создать выплату"), KeyboardButton(text="💰 Все выплаты"))
        builder.row(KeyboardButton(text="🔑 Создать код"), KeyboardButton(text="👥 Список модераторов"))
        # Добавляем кнопку истории
        builder.row(KeyboardButton(text="📢 Уведомления"), KeyboardButton(text="📜 История персонала"))
        
    return builder.as_markup(resize_keyboard=True, input_field_placeholder="Панель управления 👇")
