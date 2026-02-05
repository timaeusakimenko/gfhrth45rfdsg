from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder

def main_menu_kb(role_value: str):
    builder = ReplyKeyboardBuilder()
    builder.button(text="Профиль")
    
    if role_value == "curator":
        builder.button(text="Админ-панель")
        
    builder.adjust(2)
    return builder.as_markup(resize_keyboard=True)
