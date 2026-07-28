from aiogram.fsm.state import State, StatesGroup


class AdminAuth(StatesGroup):
    key = State()


class NewGame(StatesGroup):
    title = State()


class NewCategory(StatesGroup):
    title = State()


class NewProduct(StatesGroup):
    title = State()
    description = State()
    price = State()
    ptype = State()
    stock = State()
    content = State()


class EditProduct(StatesGroup):
    value = State()


class EditText(StatesGroup):
    value = State()


class EditPay(StatesGroup):
    value = State()


class EditPlatega(StatesGroup):
    value = State()


class SearchUser(StatesGroup):
    username = State()
