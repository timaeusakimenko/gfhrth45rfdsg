from typing import Optional
from aiogram.filters.callback_data import CallbackData

class PayoutCallback(CallbackData, prefix="pay"):
    action: str  # choose_curr, choose_serv, approve, reject
    id: int      # ID выплаты
    value: Optional[str] = None
