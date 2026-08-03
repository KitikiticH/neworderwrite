from aiogram.filters.callback_data import CallbackData


class GameCB(CallbackData, prefix="game"):
    id: int


class CatCB(CallbackData, prefix="cat"):
    id: int


class ProdCB(CallbackData, prefix="prod"):
    id: int


class NavCB(CallbackData, prefix="nav"):
    to: str
    id: int = 0


class BuyCB(CallbackData, prefix="buy"):
    product_id: int


class MethodCB(CallbackData, prefix="method"):
    order_id: int
    method: str


class PaidCB(CallbackData, prefix="paid"):
    order_id: int


class CancelOrderCB(CallbackData, prefix="cancel"):
    order_id: int


class CheckPayCB(CallbackData, prefix="checkpay"):
    order_id: int


class ModerCB(CallbackData, prefix="moder"):
    order_id: int
    action: str


class OrderInfoCB(CallbackData, prefix="oinfo"):
    order_id: int


class CabinetCB(CallbackData, prefix="cab"):
    page: int = 0


class AdmCB(CallbackData, prefix="adm"):
    section: str


class AdmGameCB(CallbackData, prefix="agame"):
    action: str
    id: int = 0


class AdmCatCB(CallbackData, prefix="acat"):
    action: str
    id: int = 0
    game_id: int = 0


class AdmProdCB(CallbackData, prefix="aprod"):
    action: str
    id: int = 0
    cat_id: int = 0
    field: str = ""


class AdmTypeCB(CallbackData, prefix="atype"):
    ptype: str


class AdmUsersCB(CallbackData, prefix="ausers"):
    action: str
    page: int = 0


class AdmPayCB(CallbackData, prefix="apay"):
    method: str


class AdmPlategaCB(CallbackData, prefix="aplat"):
    action: str
    value: str = ""


class AdmLogCB(CallbackData, prefix="alog"):
    action: str
    lines: int = 30


class AdmTextCB(CallbackData, prefix="atext"):
    key: str
    mode: str


class ConfirmCB(CallbackData, prefix="confirm"):
    what: str
    id: int
