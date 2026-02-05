from aiogram.fsm.state import State, StatesGroup

class AuthSG(StatesGroup):
    waiting_for_code = State()
    reading_rules = State()

class PayoutSG(StatesGroup):
    waiting_for_comment = State()       # Подтверждение (Выдал)
    waiting_for_reject_reason = State() # Отказ (Причина)
