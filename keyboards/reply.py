from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

BTN_CATALOG = "🟢 Каталог"
BTN_CABINET = "🟢 Мой кабинет"
BTN_RULES = "🔵 Правила"
BTN_SUPPORT = "🔴 Тех.Поддержка"
BTN_ADMIN = "⚙️ Админ-панель"


def main_menu(is_admin: bool = False) -> ReplyKeyboardMarkup:
    rows = [
        [KeyboardButton(text=BTN_CATALOG), KeyboardButton(text=BTN_CABINET)],
        [KeyboardButton(text=BTN_RULES), KeyboardButton(text=BTN_SUPPORT)],
    ]
    if is_admin:
        rows.append([KeyboardButton(text=BTN_ADMIN)])

    return ReplyKeyboardMarkup(
        keyboard=rows,
        resize_keyboard=True,
        input_field_placeholder="Выберите раздел",
    )
