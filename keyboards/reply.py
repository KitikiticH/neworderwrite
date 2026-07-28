from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

BTN_CATALOG = "🟢 Каталог"
BTN_CABINET = "🟢 Мой кабинет"
BTN_RULES = "🔵 Правила"
BTN_SUPPORT = "🔴 Тех.Поддержка"

main_menu = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text=BTN_CATALOG), KeyboardButton(text=BTN_CABINET)],
        [KeyboardButton(text=BTN_RULES), KeyboardButton(text=BTN_SUPPORT)],
    ],
    resize_keyboard=True,
    input_field_placeholder="Выберите раздел",
)
