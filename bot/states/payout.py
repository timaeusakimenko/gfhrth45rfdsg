from aiogram.fsm.state import State, StatesGroup

class PayoutSG(StatesGroup):
    waiting_for_comment = State() # Куратор пишет коммент при выдаче
