from aiogram.types import InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder

from callbacks import (
    AdmCB, AdmCatCB, AdmGameCB, AdmLogCB, AdmPayCB, AdmPlategaCB, AdmProdCB,
    AdmTextCB, AdmTypeCB, AdmUsersCB, BuyCB, CancelOrderCB, CatCB, CheckPayCB,
    ConfirmCB, GameCB, MethodCB, ModerCB, NavCB, OrderInfoCB, PaidCB, ProdCB,
)
from database import db
from utils import money


def games_kb(games) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for game in games:
        kb.button(text=f"🎮 {game['title']}", callback_data=GameCB(id=game["id"]))
    kb.adjust(2)
    return kb.as_markup()


def categories_kb(categories, game_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for cat in categories:
        kb.button(text=f"📂 {cat['title']}", callback_data=CatCB(id=cat["id"]))
    kb.adjust(2)
    kb.row()
    kb.button(text="⬅️ К играм", callback_data=NavCB(to="games"))
    return kb.as_markup()


def products_kb(products, game_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for prod in products:
        kb.button(
            text=f"{prod['title']} — {money(prod['price'])}",
            callback_data=ProdCB(id=prod["id"]),
        )
    kb.adjust(1)
    kb.row()
    kb.button(text="⬅️ К категориям", callback_data=NavCB(to="cats", id=game_id))
    return kb.as_markup()


def product_kb(product) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="💳 Оплатить", callback_data=BuyCB(product_id=product["id"]))
    kb.button(
        text="⬅️ К товарам",
        callback_data=NavCB(to="prods", id=product["category_id"]),
    )
    kb.adjust(1)
    return kb.as_markup()


def methods_kb(order_id: int, methods: list[str]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for method in methods:
        kb.button(
            text=db.method_name(method),
            callback_data=MethodCB(order_id=order_id, method=method),
        )
    kb.adjust(1)
    kb.row()
    kb.button(text="✖️ Отмена", callback_data=CancelOrderCB(order_id=order_id))
    return kb.as_markup()


def platega_kb(order_id: int, pay_url: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="💳 Перейти к оплате", url=pay_url)
    kb.button(text="🔄 Проверить оплату", callback_data=CheckPayCB(order_id=order_id))
    kb.button(text="✖️ Отмена", callback_data=CancelOrderCB(order_id=order_id))
    kb.adjust(1)
    return kb.as_markup()


def paid_kb(order_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="✅ Я оплатил", callback_data=PaidCB(order_id=order_id))
    kb.button(text="✖️ Отмена", callback_data=CancelOrderCB(order_id=order_id))
    kb.adjust(1)
    return kb.as_markup()


def moderation_kb(order_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="✅ Подтвердить", callback_data=ModerCB(order_id=order_id, action="ok"))
    kb.button(text="❌ Отклонить", callback_data=ModerCB(order_id=order_id, action="no"))
    kb.adjust(2)
    return kb.as_markup()


def cabinet_kb(orders) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for order in orders:
        kb.button(
            text=f"#{order['id']} · {order['product_title']}",
            callback_data=OrderInfoCB(order_id=order["id"]),
        )
    kb.adjust(1)
    return kb.as_markup()


def order_back_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="⬅️ К покупкам", callback_data=OrderInfoCB(order_id=0))
    return kb.as_markup()


def admin_menu_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="📦 Редактирование лотов", callback_data=AdmCB(section="lots"))
    kb.button(text="🛟 Контакты ТП", callback_data=AdmCB(section="support"))
    kb.button(text="👥 Пользователи", callback_data=AdmCB(section="users"))
    kb.button(text="📜 Редактирование правил", callback_data=AdmCB(section="rules"))
    kb.button(text="💳 Реквизиты оплаты", callback_data=AdmCB(section="pay"))
    kb.button(text="📊 Статистика продаж", callback_data=AdmCB(section="stats"))
    kb.button(text="🩺 Диагностика", callback_data=AdmCB(section="diag"))
    kb.adjust(1)
    return kb.as_markup()


def adm_diag_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="📋 Последние записи", callback_data=AdmLogCB(action="tail"))
    kb.button(text="⚠️ Только ошибки", callback_data=AdmLogCB(action="errors"))
    kb.button(text="🔌 Только Platega", callback_data=AdmLogCB(action="platega"))
    kb.adjust(1)
    kb.row()
    kb.button(text="📎 Скачать весь лог", callback_data=AdmLogCB(action="file"))
    kb.button(text="🧹 Очистить лог", callback_data=AdmLogCB(action="ask_clear"))
    kb.adjust(1)
    kb.row()
    kb.button(text="⬅️ В меню", callback_data=AdmCB(section="root"))
    return kb.as_markup()


def adm_log_kb(action: str, lines: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    if lines < 200:
        kb.button(text="📜 Показать больше", callback_data=AdmLogCB(action=action, lines=lines * 3))
    kb.button(text="🔄 Обновить", callback_data=AdmLogCB(action=action, lines=lines))
    kb.button(text="⬅️ К диагностике", callback_data=AdmCB(section="diag"))
    kb.adjust(1)
    return kb.as_markup()


def adm_clear_log_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="🧹 Да, очистить", callback_data=AdmLogCB(action="clear"))
    kb.button(text="⬅️ Отмена", callback_data=AdmCB(section="diag"))
    kb.adjust(1)
    return kb.as_markup()


def back_to_menu_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="⬅️ В меню", callback_data=AdmCB(section="root"))
    return kb.as_markup()


def adm_games_kb(games) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for game in games:
        kb.button(text=f"🎮 {game['title']}", callback_data=AdmGameCB(action="open", id=game["id"]))
    kb.adjust(2)
    kb.row()
    kb.button(text="➕ Добавить новую игру", callback_data=AdmGameCB(action="add"))
    kb.row()
    kb.button(text="⬅️ В меню", callback_data=AdmCB(section="root"))
    return kb.as_markup()


def adm_categories_kb(categories, game_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for cat in categories:
        kb.button(
            text=f"📂 {cat['title']}",
            callback_data=AdmCatCB(action="open", id=cat["id"], game_id=game_id),
        )
    kb.adjust(2)
    kb.row()
    kb.button(
        text="➕ Добавить новую категорию",
        callback_data=AdmCatCB(action="add", game_id=game_id),
    )
    kb.row()
    kb.button(text="🗑 Удалить игру", callback_data=AdmGameCB(action="del", id=game_id))
    kb.row()
    kb.button(text="⬅️ К играм", callback_data=AdmCB(section="lots"))
    return kb.as_markup()


def adm_products_kb(products, cat_id: int, game_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for prod in products:
        mark = "🟢" if prod["is_active"] else "⚪️"
        kb.button(
            text=f"{mark} {prod['title']} — {money(prod['price'])}",
            callback_data=AdmProdCB(action="open", id=prod["id"], cat_id=cat_id),
        )
    kb.adjust(1)
    kb.row()
    kb.button(text="➕ Добавить товар", callback_data=AdmProdCB(action="add", cat_id=cat_id))
    kb.row()
    kb.button(
        text="🗑 Удалить категорию",
        callback_data=AdmCatCB(action="del", id=cat_id, game_id=game_id),
    )
    kb.row()
    kb.button(text="⬅️ К категориям", callback_data=AdmGameCB(action="open", id=game_id))
    return kb.as_markup()


def adm_product_kb(product) -> InlineKeyboardMarkup:
    pid, cid = product["id"], product["category_id"]
    kb = InlineKeyboardBuilder()
    kb.button(text="✏️ Название", callback_data=AdmProdCB(action="edit", id=pid, field="title"))
    kb.button(text="✏️ Описание", callback_data=AdmProdCB(action="edit", id=pid, field="description"))
    kb.button(text="💰 Цена", callback_data=AdmProdCB(action="edit", id=pid, field="price"))
    if product["ptype"] == "multi":
        kb.button(text="➕ Пополнить остаток", callback_data=AdmProdCB(action="edit", id=pid, field="refill"))
        kb.adjust(2, 2)
    else:
        kb.button(text="📤 Выдаваемые данные", callback_data=AdmProdCB(action="edit", id=pid, field="content"))
        kb.button(text="🔢 Количество", callback_data=AdmProdCB(action="edit", id=pid, field="stock"))
        kb.adjust(2, 2, 1)
    kb.row()
    kb.button(
        text="⏸ Снять с продажи" if product["is_active"] else "▶️ Вернуть в продажу",
        callback_data=AdmProdCB(action="toggle", id=pid, cat_id=cid),
    )
    kb.row()
    kb.button(text="🗑 Удалить товар", callback_data=AdmProdCB(action="del", id=pid, cat_id=cid))
    kb.row()
    kb.button(text="⬅️ К товарам", callback_data=AdmCatCB(action="open", id=cid))
    return kb.as_markup()


def adm_types_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="1️⃣ Одноразовый", callback_data=AdmTypeCB(ptype="single"))
    kb.button(text="🔢 Многоразовый", callback_data=AdmTypeCB(ptype="multi"))
    kb.button(text="♾ Бесконечный", callback_data=AdmTypeCB(ptype="infinite"))
    kb.adjust(1)
    return kb.as_markup()


def confirm_del_kb(what: str, obj_id: int) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="🗑 Да, удалить", callback_data=ConfirmCB(what=what, id=obj_id))
    kb.button(text="⬅️ Отмена", callback_data=AdmCB(section="lots"))
    kb.adjust(1)
    return kb.as_markup()


def adm_text_kb(key: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="✏️ Изменить полностью", callback_data=AdmTextCB(key=key, mode="set"))
    kb.button(text="➕ Дополнить", callback_data=AdmTextCB(key=key, mode="append"))
    kb.adjust(1)
    kb.row()
    kb.button(text="⬅️ В меню", callback_data=AdmCB(section="root"))
    return kb.as_markup()


def adm_users_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="👥 Все пользователи", callback_data=AdmUsersCB(action="all"))
    kb.button(text="🛒 Покупатели", callback_data=AdmUsersCB(action="buyers"))
    kb.adjust(1)
    kb.row()
    kb.button(text="⬅️ В меню", callback_data=AdmCB(section="root"))
    return kb.as_markup()


def adm_users_list_kb(action: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(
        text="🔍 Поиск по юзернейму",
        callback_data=AdmUsersCB(action=f"search_{action}"),
    )
    kb.button(text="⬅️ Назад", callback_data=AdmCB(section="users"))
    kb.adjust(1)
    return kb.as_markup()


def adm_pay_kb() -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="💳 Карта", callback_data=AdmPayCB(method="card"))
    kb.button(text="⚡️ СБП", callback_data=AdmPayCB(method="sbp"))
    kb.button(text="🪙 Криптовалюта (p2p)", callback_data=AdmPayCB(method="crypto"))
    kb.button(text="🔌 Платёжный агрегатор (Platega)", callback_data=AdmPlategaCB(action="open"))
    kb.adjust(1)
    kb.row()
    kb.button(text="⬅️ В меню", callback_data=AdmCB(section="root"))
    return kb.as_markup()


def adm_platega_kb(enabled: bool) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="🆔 Merchant ID", callback_data=AdmPlategaCB(action="set", value="merchant"))
    kb.button(text="🔑 Секретный ключ", callback_data=AdmPlategaCB(action="set", value="secret"))
    kb.adjust(2)
    kb.row()
    kb.button(text="🧾 Метод оплаты", callback_data=AdmPlategaCB(action="methods"))
    kb.row()
    kb.button(text="📮 Callback URL", callback_data=AdmPlategaCB(action="url"))
    kb.row()
    kb.button(text="🔍 Проверить связь", callback_data=AdmPlategaCB(action="check"))
    kb.row()
    kb.button(text="🧪 Тестовый счёт (диагностика)", callback_data=AdmPlategaCB(action="probe_menu"))
    kb.row()
    kb.button(
        text="🔴 Выключить приём" if enabled else "🟢 Включить приём",
        callback_data=AdmPlategaCB(action="toggle"),
    )
    kb.row()
    kb.button(text="⬅️ Назад", callback_data=AdmCB(section="pay"))
    return kb.as_markup()


def adm_callback_kb(has_override: bool) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="🌐 Определить по IP сервера", callback_data=AdmPlategaCB(action="url_detect"))
    kb.button(text="✏️ Указать домен вручную", callback_data=AdmPlategaCB(action="url_manual"))
    kb.button(text="🔎 Проверить доступность", callback_data=AdmPlategaCB(action="url_probe"))
    if has_override:
        kb.button(text="♻️ Сбросить к .env", callback_data=AdmPlategaCB(action="url_reset"))
    kb.adjust(1)
    kb.row()
    kb.button(text="⬅️ Назад", callback_data=AdmPlategaCB(action="open"))
    return kb.as_markup()


def adm_platega_methods_kb(methods: dict, enabled: list[str]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for code, title in methods.items():
        mark = "✅" if code in enabled else "⚪️"
        kb.button(
            text=f"{mark} {title}",
            callback_data=AdmPlategaCB(action="method", value=code),
        )
    kb.adjust(1)
    kb.row()
    kb.button(text="⬅️ Назад", callback_data=AdmPlategaCB(action="open"))
    return kb.as_markup()


def adm_probe_kb(methods: dict, enabled: list[str]) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    for code in enabled:
        kb.button(
            text=f"🧪 {methods.get(code, code)}",
            callback_data=AdmPlategaCB(action="probe", value=code),
        )
    kb.adjust(1)
    kb.row()
    kb.button(text="⬅️ Назад", callback_data=AdmPlategaCB(action="open"))
    return kb.as_markup()


def adm_pay_edit_kb(method: str) -> InlineKeyboardMarkup:
    kb = InlineKeyboardBuilder()
    kb.button(text="✏️ Изменить", callback_data=AdmPayCB(method=f"edit_{method}"))
    kb.button(text="🧹 Очистить", callback_data=AdmPayCB(method=f"clear_{method}"))
    kb.adjust(2)
    kb.row()
    kb.button(text="⬅️ Назад", callback_data=AdmCB(section="pay"))
    return kb.as_markup()
