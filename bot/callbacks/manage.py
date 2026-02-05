from typing import Optional
from aiogram.filters.callback_data import CallbackData

class ManageCallback(CallbackData, prefix="mng"):
    action: str  # open, warn, unwarn, kick, set_nick, back, dm
    user_id: int 

class PayoutNavCallback(CallbackData, prefix="paynav"):
    action: str # prev, next, ignore, open
    page: int
    payout_id: Optional[int] = None

class HistoryCallback(CallbackData, prefix="hist"):
    action: str # prev, next, ignore, open
    page: int
    log_id: Optional[int] = None # ID записи в логе
