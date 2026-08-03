import json

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import BaseFilter, Command
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, FSInputFile, Message

from callbacks import (
    AdmCB, AdmCatCB, AdmGameCB, AdmLogCB, AdmPayCB, AdmPlategaCB, AdmProdCB,
    AdmTextCB, AdmTypeCB, AdmUsersCB, ConfirmCB,
)
import netinfo
from config import DB_PATH, LOG_FILE
from database import db
from keyboards import inline as ikb
from keyboards.reply import BTN_ADMIN, main_menu
from logger import log
from payments import platega
from states import (
    AdminAuth, EditPay, EditPlatega, EditProduct, EditText, NewCategory,
    NewGame, NewProduct, SearchUser,
)
from utils import (
    ITEM_SEPARATOR, check_key, esc, money, preview, read_key, rotate_key, split_items,
)

auth_router = Router()
router = Router()


class IsAdmin(BaseFilter):
    async def __call__(self, event: Message | CallbackQuery) -> bool:
        return await db.has_admin_rights(event.from_user.id)


router.message.filter(IsAdmin())
router.callback_query.filter(IsAdmin())

PAY_KEYS = {"card": "pay_card", "sbp": "pay_sbp", "crypto": "pay_crypto"}
PAY_PROMPTS = {
    "card": "Отправьте реквизиты карты (номер, банк, получатель).",
    "sbp": "Отправьте реквизиты СБП (номер телефона, банк, получатель).",
    "crypto": "Отправьте реквизиты для перевода криптовалюты: сеть, монету "
              "и адрес кошелька.\n\nНапример:\n<code>USDT TRC-20\n"
              "TXYZabc...123</code>\n\nМожно указать несколько сетей — покупатель увидит текст целиком.",
}
PLATEGA_PROMPTS = {
    "merchant": "Отправьте Merchant ID из личного кабинета Platega "
                "(раздел «Настройки проекта»).",
    "secret": "Отправьте секретный ключ (X-Secret) из личного кабинета Platega.",
}
TEXT_TITLES = {"support": "Контакты тех. поддержки", "rules": "Правила"}

MENU_TITLE = "⚙️ <b>Админ-панель</b>\n\nВыберите раздел:"

ITEMS_PROMPT = (
    "Отправьте <b>единицы товара</b>. Разделяйте их сочетанием "
    f"<code>{ITEM_SEPARATOR}</code> — обратный слеш и буква n.\n\n"
    "Внутри одной единицы можно писать сколько угодно строк и символов: "
    "переносы строк сохранятся как есть.\n\n"
    "Пример — два аккаунта по две строки каждый:\n"
    "<code>login: ivan\npass: 12345\\nlogin: petr\npass: 67890</code>"
)


def items_note(text: str, count: int) -> str:
    if count > 1 or ITEM_SEPARATOR in text or "\n" not in text.strip():
        return ""
    return (
        f"\n\n⚠️ Разделитель <code>{ITEM_SEPARATOR}</code> не найден, поэтому "
        "весь текст сохранён как <b>одна</b> единица. Если нужно разделить — "
        "пополните остаток заново, расставив разделители."
    )


@router.message(F.text == BTN_ADMIN)
async def adm_button(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(MENU_TITLE, reply_markup=ikb.admin_menu_kb())


async def safe_edit(message: Message, text: str, markup=None) -> None:
    try:
        await message.edit_text(text, reply_markup=markup)
    except TelegramBadRequest as exc:
        if "message is not modified" not in str(exc):
            raise


async def send_long(message: Message, text: str, markup=None) -> None:
    limit = 3900
    lines, chunk = text.split("\n"), ""
    parts = []
    for line in lines:
        if len(chunk) + len(line) + 1 > limit:
            parts.append(chunk)
            chunk = ""
        chunk += line + "\n"
    parts.append(chunk)
    for i, part in enumerate(parts):
        await message.answer(part, reply_markup=markup if i == len(parts) - 1 else None)


@auth_router.message(Command("apanel"))
async def apanel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await db.upsert_user(
        message.from_user.id, message.from_user.username, message.from_user.full_name
    )

    if await db.has_admin_rights(message.from_user.id):
        await message.answer(MENU_TITLE, reply_markup=ikb.admin_menu_kb())
        return

    await state.set_state(AdminAuth.key)
    await message.answer(
        "🔐 Доступ к админ-панели закрыт.\n\n"
        "Отправьте одноразовый ключ из файла <code>adm-key.txt</code>."
    )


@auth_router.message(AdminAuth.key, F.text)
async def check_admin_key(message: Message, state: FSMContext) -> None:
    if not check_key(message.text):
        await state.clear()
        log.error(f"Неверный ключ от {message.from_user.id} (@{message.from_user.username})")
        await message.answer("❌ Неверный ключ. Попробуйте снова: /apanel")
        return

    await state.clear()
    await db.set_admin(message.from_user.id, True)
    new_key = rotate_key()
    log.success(f"Новый админ: {message.from_user.id} (@{message.from_user.username})")

    await message.answer(
        "✅ Доступ открыт. Ключ был одноразовым и уже недействителен.\n\n"
        f"🔑 Новый ключ записан в <code>adm-key.txt</code>:\n<code>{new_key}</code>\n\n"
        "В главном меню появилась кнопка «⚙️ Админ-панель» — она видна только вам.",
        reply_markup=main_menu(is_admin=True),
    )
    await message.answer(MENU_TITLE, reply_markup=ikb.admin_menu_kb())


@router.callback_query(AdmCB.filter(F.section == "root"))
async def adm_root(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await safe_edit(call.message, MENU_TITLE, ikb.admin_menu_kb())
    await call.answer()


@router.callback_query(AdmCB.filter(F.section == "lots"))
async def adm_lots(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    games = await db.get_games()
    await safe_edit(
        call.message,
        "📦 <b>Редактирование лотов</b>\n\nШаг 1 — выберите игру:",
        ikb.adm_games_kb(games),
    )
    await call.answer()


@router.callback_query(AdmGameCB.filter(F.action == "add"))
async def adm_game_add(call: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(NewGame.title)
    await call.message.answer("Отправьте название новой игры:")
    await call.answer()


@router.message(NewGame.title, F.text)
async def adm_game_save(message: Message, state: FSMContext) -> None:
    await state.clear()
    title = message.text.strip()
    try:
        await db.add_game(title)
    except Exception:
        await message.answer("❌ Игра с таким названием уже есть.")
    else:
        await message.answer(f"✅ Игра «{esc(title)}» добавлена.")
    games = await db.get_games()
    await message.answer("📦 Шаг 1 — выберите игру:", reply_markup=ikb.adm_games_kb(games))


@router.callback_query(AdmGameCB.filter(F.action == "del"))
async def adm_game_del(call: CallbackQuery, callback_data: AdmGameCB) -> None:
    game = await db.get_game(callback_data.id)
    if game is None:
        await call.answer("Игра не найдена.", show_alert=True)
        return
    await safe_edit(
        call.message,
        f"🗑 Удалить игру «{esc(game['title'])}»?\n\n"
        "Вместе с ней исчезнут все её категории и товары.",
        ikb.confirm_del_kb("game", game["id"]),
    )
    await call.answer()


async def render_categories(message: Message, game_id: int) -> None:
    game = await db.get_game(game_id)
    if game is None:
        await safe_edit(message, "Игра удалена.", ikb.back_to_menu_kb())
        return
    categories = await db.get_categories(game_id)
    await safe_edit(
        message,
        f"🎮 <b>{esc(game['title'])}</b>\n\nШаг 2 — выберите категорию товаров:",
        ikb.adm_categories_kb(categories, game_id),
    )


@router.callback_query(AdmGameCB.filter(F.action == "open"))
async def adm_game_open(call: CallbackQuery, callback_data: AdmGameCB, state: FSMContext) -> None:
    await state.clear()
    await render_categories(call.message, callback_data.id)
    await call.answer()


@router.callback_query(AdmCatCB.filter(F.action == "add"))
async def adm_cat_add(call: CallbackQuery, callback_data: AdmCatCB, state: FSMContext) -> None:
    await state.set_state(NewCategory.title)
    await state.update_data(game_id=callback_data.game_id)
    await call.message.answer("Отправьте название новой категории:")
    await call.answer()


@router.message(NewCategory.title, F.text)
async def adm_cat_save(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()
    title = message.text.strip()
    await db.add_category(data["game_id"], title)
    await message.answer(f"✅ Категория «{esc(title)}» добавлена.")

    game = await db.get_game(data["game_id"])
    categories = await db.get_categories(data["game_id"])
    await message.answer(
        f"🎮 <b>{esc(game['title'])}</b>\n\nШаг 2 — выберите категорию товаров:",
        reply_markup=ikb.adm_categories_kb(categories, data["game_id"]),
    )


@router.callback_query(AdmCatCB.filter(F.action == "del"))
async def adm_cat_del(call: CallbackQuery, callback_data: AdmCatCB) -> None:
    category = await db.get_category(callback_data.id)
    if category is None:
        await call.answer("Категория не найдена.", show_alert=True)
        return
    await safe_edit(
        call.message,
        f"🗑 Удалить категорию «{esc(category['title'])}»?\n\n"
        "Все товары внутри неё тоже будут удалены.",
        ikb.confirm_del_kb("cat", category["id"]),
    )
    await call.answer()


async def render_products(message: Message, cat_id: int) -> None:
    category = await db.get_category(cat_id)
    if category is None:
        await safe_edit(message, "Категория удалена.", ikb.back_to_menu_kb())
        return
    products = await db.get_products(cat_id)
    await safe_edit(
        message,
        f"🎮 <b>{esc(category['game_title'])}</b> → 📂 <b>{esc(category['title'])}</b>\n\n"
        "Шаг 3 — товары в категории:",
        ikb.adm_products_kb(products, cat_id, category["game_id"]),
    )


@router.callback_query(AdmCatCB.filter(F.action == "open"))
async def adm_cat_open(call: CallbackQuery, callback_data: AdmCatCB, state: FSMContext) -> None:
    await state.clear()
    await render_products(call.message, callback_data.id)
    await call.answer()


async def product_card(product) -> str:
    stock = "♾ бесконечно" if product["ptype"] == "infinite" else f"{product['stock']} шт."
    head = (
        f"🛍 <b>{esc(product['title'])}</b>\n\n"
        f"📝 {esc(product['description']) or '<i>без описания</i>'}\n\n"
        f"💰 Цена: <b>{money(product['price'])}</b>\n"
        f"🏷 Тип: {db.TYPE_NAMES.get(product['ptype'], product['ptype'])}\n"
        f"📦 Остаток: {stock}\n"
        f"🔘 Статус: {'в продаже' if product['is_active'] else 'снят с продажи'}\n\n"
    )

    if product["ptype"] != "multi":
        return head + (
            f"📤 <b>Выдаётся покупателю:</b>\n<code>{esc(product['content']) or '—'}</code>"
        )

    items = await db.get_items(product["id"])
    sold = await db.sold_count(product["id"])
    shown = "\n".join(
        f"{i}. <code>{esc(preview(item['content']))}</code>"
        for i, item in enumerate(items[:5], 1)
    )
    if len(items) > 5:
        shown += f"\n…и ещё {len(items) - 5} шт."
    return head + (
        f"📤 <b>Единицы товара</b> (продано: {sold}, выдаются по одной "
        f"в порядке загрузки):\n{shown or '<i>остаток пуст</i>'}\n\n"
        f"<i>Многострочные единицы показаны свёрнутыми, ⏎ — перенос строки.</i>"
    )


@router.callback_query(AdmProdCB.filter(F.action == "open"))
async def adm_prod_open(call: CallbackQuery, callback_data: AdmProdCB, state: FSMContext) -> None:
    await state.clear()
    product = await db.get_product(callback_data.id)
    if product is None:
        await call.answer("Товар не найден.", show_alert=True)
        return
    await safe_edit(call.message, await product_card(product), ikb.adm_product_kb(product))
    await call.answer()


@router.callback_query(AdmProdCB.filter(F.action == "toggle"))
async def adm_prod_toggle(call: CallbackQuery, callback_data: AdmProdCB) -> None:
    await db.toggle_product(callback_data.id)
    product = await db.get_product(callback_data.id)
    await safe_edit(call.message, await product_card(product), ikb.adm_product_kb(product))
    await call.answer("Статус изменён")


@router.callback_query(AdmProdCB.filter(F.action == "del"))
async def adm_prod_del(call: CallbackQuery, callback_data: AdmProdCB) -> None:
    product = await db.get_product(callback_data.id)
    if product is None:
        await call.answer("Товар не найден.", show_alert=True)
        return
    await safe_edit(
        call.message,
        f"🗑 Удалить товар «{esc(product['title'])}»?",
        ikb.confirm_del_kb("prod", product["id"]),
    )
    await call.answer()


@router.callback_query(AdmProdCB.filter(F.action == "add"))
async def adm_prod_add(call: CallbackQuery, callback_data: AdmProdCB, state: FSMContext) -> None:
    await state.set_state(NewProduct.title)
    await state.update_data(cat_id=callback_data.cat_id)
    await call.message.answer("Шаг 4 — отправьте <b>название</b> товара:")
    await call.answer()


@router.message(NewProduct.title, F.text)
async def new_prod_title(message: Message, state: FSMContext) -> None:
    await state.update_data(title=message.text.strip())
    await state.set_state(NewProduct.description)
    await message.answer("Отправьте <b>описание</b> товара (или «-», чтобы пропустить):")


@router.message(NewProduct.description, F.text)
async def new_prod_desc(message: Message, state: FSMContext) -> None:
    text = message.text.strip()
    await state.update_data(description="" if text == "-" else text)
    await state.set_state(NewProduct.price)
    await message.answer("Отправьте <b>цену</b> в рублях (например 349 или 349.90):")


@router.message(NewProduct.price, F.text)
async def new_prod_price(message: Message, state: FSMContext) -> None:
    try:
        price = float(message.text.strip().replace(",", "."))
        if price < 0:
            raise ValueError
    except ValueError:
        await message.answer("❌ Цена должна быть неотрицательным числом. Попробуйте ещё раз:")
        return
    await state.update_data(price=price)
    await state.set_state(NewProduct.ptype)
    await message.answer(
        "Выберите <b>тип товара</b>:\n\n"
        "1️⃣ <b>Одноразовый</b> — исчезнет сразу после первой продажи\n"
        "🔢 <b>Многоразовый</b> — запас единиц, каждому покупателю выдаётся своя\n"
        "♾ <b>Бесконечный</b> — продаётся, пока вы не удалите его вручную",
        reply_markup=ikb.adm_types_kb(),
    )


@router.callback_query(NewProduct.ptype, AdmTypeCB.filter())
async def new_prod_type(call: CallbackQuery, callback_data: AdmTypeCB, state: FSMContext) -> None:
    await state.update_data(ptype=callback_data.ptype)
    await state.set_state(NewProduct.content)
    if callback_data.ptype == "multi":
        await state.update_data(stock=0)
        await call.message.answer(
            f"Шаг 5 — {ITEMS_PROMPT}\n\n"
            "Количество в наличии станет равно числу единиц. Каждый покупатель "
            "получит свою — первая продажа заберёт первую, вторая вторую."
        )
    else:
        await state.update_data(stock=1 if callback_data.ptype == "single" else -1)
        await call.message.answer(
            "Шаг 5 — отправьте <b>данные, которые получит покупатель</b> "
            "(ключ, логин:пароль, ссылка, инструкция):"
        )
    await call.answer()


@router.message(NewProduct.content, F.text)
async def new_prod_save(message: Message, state: FSMContext) -> None:
    data = await state.get_data()

    items = None
    if data["ptype"] == "multi":
        items = split_items(message.text)
        if not items:
            await message.answer("❌ Не нашёл ни одной единицы товара. Попробуйте ещё раз:")
            return

    await state.clear()
    await db.add_product(
        cat_id=data["cat_id"],
        title=data["title"],
        description=data["description"],
        price=data["price"],
        ptype=data["ptype"],
        stock=data["stock"],
        content=message.text if items is None else "",
        items=items,
    )
    log.success(f"Добавлен товар «{data['title']}» за {data['price']}")

    note = ""
    if data["ptype"] == "infinite":
        stock = "♾ бесконечно"
    elif items is not None:
        stock = f"{len(items)} шт."
        note = items_note(message.text, len(items))
    else:
        stock = "1 шт."

    await message.answer(
        f"✅ Товар внесён в базу и готов к автовыдаче.\n\n"
        f"🛍 {esc(data['title'])}\n"
        f"💰 {money(data['price'])}\n"
        f"🏷 {db.TYPE_NAMES[data['ptype']]} · {stock}{note}"
    )

    category = await db.get_category(data["cat_id"])
    products = await db.get_products(data["cat_id"])
    await message.answer(
        f"🎮 <b>{esc(category['game_title'])}</b> → 📂 <b>{esc(category['title'])}</b>\n\n"
        "Шаг 3 — товары в категории:",
        reply_markup=ikb.adm_products_kb(products, data["cat_id"], category["game_id"]),
    )


FIELD_PROMPTS = {
    "title": "Отправьте новое <b>название</b> товара:",
    "description": "Отправьте новое <b>описание</b> товара:",
    "price": "Отправьте новую <b>цену</b> (например 349 или 349.90):",
    "content": "Отправьте новые <b>данные для выдачи покупателю</b>:",
    "stock": "Отправьте новый <b>остаток</b> (целое число, "
             "<code>-1</code> = бесконечный товар):",
    "refill": f"{ITEMS_PROMPT}\n\nОни добавятся к текущему остатку.",
}


@router.callback_query(AdmProdCB.filter(F.action == "edit"))
async def adm_prod_edit(call: CallbackQuery, callback_data: AdmProdCB, state: FSMContext) -> None:
    await state.set_state(EditProduct.value)
    await state.update_data(product_id=callback_data.id, field=callback_data.field)
    await call.message.answer(FIELD_PROMPTS[callback_data.field])
    await call.answer()


@router.message(EditProduct.value, F.text)
async def adm_prod_edit_save(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    field, product_id = data["field"], data["product_id"]

    if field == "refill":
        items = split_items(message.text)
        if not items:
            await message.answer("❌ Не нашёл ни одной единицы товара. Попробуйте ещё раз:")
            return
        await state.clear()
        left = await db.add_items(product_id, items)
        product = await db.get_product(product_id)
        await message.answer(
            f"✅ Добавлено единиц: {len(items)}. Теперь в наличии: {left}."
            f"{items_note(message.text, len(items))}"
        )
        await message.answer(await product_card(product), reply_markup=ikb.adm_product_kb(product))
        return

    value = message.text if field == "content" else message.text.strip()
    if field == "price":
        try:
            value = float(value.replace(",", "."))
            if value < 0:
                raise ValueError
        except ValueError:
            await message.answer("❌ Цена должна быть неотрицательным числом:")
            return
    elif field == "stock":
        try:
            value = int(value)
            if value < -1:
                raise ValueError
        except ValueError:
            await message.answer("❌ Нужно целое число (или -1 для бесконечного):")
            return

    await state.clear()
    if field == "stock":
        await db.set_stock(product_id, value)
    else:
        await db.update_product(product_id, field, value)

    product = await db.get_product(product_id)
    await message.answer("✅ Изменения сохранены.")
    await message.answer(await product_card(product), reply_markup=ikb.adm_product_kb(product))


@router.callback_query(ConfirmCB.filter())
async def adm_confirm_del(call: CallbackQuery, callback_data: ConfirmCB) -> None:
    if callback_data.what == "game":
        await db.del_game(callback_data.id)
        games = await db.get_games()
        await safe_edit(
            call.message, "🗑 Игра удалена.\n\nШаг 1 — выберите игру:", ikb.adm_games_kb(games)
        )
    elif callback_data.what == "cat":
        category = await db.get_category(callback_data.id)
        game_id = category["game_id"] if category else 0
        await db.del_category(callback_data.id)
        await render_categories(call.message, game_id)
    elif callback_data.what == "prod":
        product = await db.get_product(callback_data.id)
        cat_id = product["category_id"] if product else 0
        await db.del_product(callback_data.id)
        await render_products(call.message, cat_id)
    await call.answer("Удалено")


@router.callback_query(AdmCB.filter(F.section.in_({"support", "rules"})))
async def adm_text_section(call: CallbackQuery, callback_data: AdmCB, state: FSMContext) -> None:
    await state.clear()
    key = callback_data.section
    current = await db.get_setting(key)
    await safe_edit(
        call.message,
        f"📝 <b>{TEXT_TITLES[key]}</b>\n\nТекущий текст:\n\n{esc(current) or '<i>пусто</i>'}",
        ikb.adm_text_kb(key),
    )
    await call.answer()


@router.callback_query(AdmTextCB.filter())
async def adm_text_edit(call: CallbackQuery, callback_data: AdmTextCB, state: FSMContext) -> None:
    await state.set_state(EditText.value)
    await state.update_data(key=callback_data.key, mode=callback_data.mode)
    action = "Отправьте новый текст" if callback_data.mode == "set" else "Отправьте текст, который добавится в конец"
    await call.message.answer(f"{action} для раздела «{TEXT_TITLES[callback_data.key]}»:")
    await call.answer()


@router.message(EditText.value, F.text)
async def adm_text_save(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()

    if data["mode"] == "set":
        await db.set_setting(data["key"], message.text)
    else:
        await db.append_setting(data["key"], message.text)

    current = await db.get_setting(data["key"])
    await message.answer(
        f"✅ Сохранено.\n\n<b>{TEXT_TITLES[data['key']]}</b>:\n\n{esc(current)}",
        reply_markup=ikb.adm_text_kb(data["key"]),
    )


@router.callback_query(AdmCB.filter(F.section == "users"))
async def adm_users(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    total = await db.count_users()
    await safe_edit(
        call.message,
        f"👥 <b>Пользователи</b>\n\nВсего в базе: <b>{total}</b>",
        ikb.adm_users_kb(),
    )
    await call.answer()


def format_users(rows, with_stats: bool) -> str:
    if not rows:
        return "Ничего не найдено."
    lines = []
    for i, row in enumerate(rows, 1):
        name = f"@{row['username']}" if row["username"] else esc(row["full_name"])
        line = f"{i}. {name} — <code>{row['tg_id']}</code>"
        if with_stats:
            line += f" · покупок: {row['purchases']} · на {money(row['spent'])}"
        lines.append(line)
    return "\n".join(lines)


async def render_users(message: Message, action: str, search: str | None = None) -> None:
    if action == "buyers":
        rows = await db.buyers(search)
        title = "🛒 <b>Покупатели</b>"
        with_stats = True
    else:
        rows = await db.all_users(search)
        title = "👥 <b>Все пользователи</b>"
        with_stats = False

    if search:
        title += f"\nПоиск: <code>{esc(search)}</code>"
    header = f"{title}\nНайдено: <b>{len(rows)}</b>\n\n"
    await send_long(message, header + format_users(rows, with_stats), ikb.adm_users_list_kb(action))


@router.callback_query(AdmUsersCB.filter(F.action.in_({"all", "buyers"})))
async def adm_users_list(call: CallbackQuery, callback_data: AdmUsersCB, state: FSMContext) -> None:
    await state.clear()
    await render_users(call.message, callback_data.action)
    await call.answer()


@router.callback_query(AdmUsersCB.filter(F.action.startswith("search_")))
async def adm_users_search(call: CallbackQuery, callback_data: AdmUsersCB, state: FSMContext) -> None:
    await state.set_state(SearchUser.username)
    await state.update_data(action=callback_data.action.removeprefix("search_"))
    await call.message.answer("🔍 Отправьте юзернейм или его часть:")
    await call.answer()


@router.message(SearchUser.username, F.text)
async def adm_users_search_do(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()
    await render_users(message, data["action"], message.text.strip())


@router.callback_query(AdmCB.filter(F.section == "pay"))
async def adm_pay(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    active = await db.payment_methods()
    rows = [f"{'✅' if m in active else '⚪️'} {db.method_name(m)}"
            for m in ("card", "sbp", "crypto")]
    online = [m for m in active if m.startswith("api")]
    if online:
        rows += [f"✅ {db.method_name(m)}" for m in online]
    else:
        rows.append("⚪️ Онлайн-оплата (Platega)")
    status = "\n".join(rows)
    await safe_edit(
        call.message,
        "💳 <b>Реквизиты оплаты</b>\n\n"
        "Покупателю предлагаются только заполненные способы.\n\n" + status,
        ikb.adm_pay_kb(),
    )
    await call.answer()


@router.callback_query(AdmPayCB.filter(F.method.in_(set(PAY_KEYS))))
async def adm_pay_show(call: CallbackQuery, callback_data: AdmPayCB, state: FSMContext) -> None:
    await state.clear()
    method = callback_data.method
    current = await db.get_setting(PAY_KEYS[method])
    await safe_edit(
        call.message,
        f"💳 <b>{db.method_name(method)}</b>\n\n"
        f"Текущие реквизиты:\n<code>{esc(current) or '—'}</code>",
        ikb.adm_pay_edit_kb(method),
    )
    await call.answer()


@router.callback_query(AdmPayCB.filter(F.method.startswith("edit_")))
async def adm_pay_edit(call: CallbackQuery, callback_data: AdmPayCB, state: FSMContext) -> None:
    method = callback_data.method.removeprefix("edit_")
    await state.set_state(EditPay.value)
    await state.update_data(method=method)
    await call.message.answer(PAY_PROMPTS[method])
    await call.answer()


@router.callback_query(AdmPayCB.filter(F.method.startswith("clear_")))
async def adm_pay_clear(call: CallbackQuery, callback_data: AdmPayCB) -> None:
    method = callback_data.method.removeprefix("clear_")
    await db.set_setting(PAY_KEYS[method], "")
    await safe_edit(
        call.message,
        f"💳 <b>{db.method_name(method)}</b>\n\nТекущие реквизиты:\n<code>—</code>",
        ikb.adm_pay_edit_kb(method),
    )
    await call.answer("Очищено")


@router.message(EditPay.value, F.text)
async def adm_pay_save(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()
    await db.set_setting(PAY_KEYS[data["method"]], message.text)
    await message.answer(
        f"✅ Реквизиты «{db.method_name(data['method'])}» сохранены:\n"
        f"<code>{esc(message.text)}</code>",
        reply_markup=ikb.adm_pay_edit_kb(data["method"]),
    )


def mask(value: str) -> str:
    value = value.strip()
    if not value:
        return "—"
    if len(value) <= 8:
        return value[0] + "•" * (len(value) - 1)
    return f"{value[:4]}…{value[-4:]}"


async def platega_screen(message: Message) -> None:
    merchant, secret = await platega.credentials()
    enabled = await db.get_setting("platega_enabled") == "1"
    codes = await db.platega_methods()
    ready = await db.platega_ready()

    methods = "\n".join(f"   • {esc(platega.METHODS.get(c, c))}" for c in codes)
    url = await netinfo.callback_url()
    callback = f"<code>{esc(url)}</code>" if url else "<i>не задан</i>"

    await safe_edit(
        message,
        "🔌 <b>Платёжный агрегатор Platega</b>\n\n"
        f"Приём оплаты: <b>{'включён' if enabled else 'выключен'}</b>\n"
        f"Готовность: {'✅ настроен' if ready else '⚠️ не хватает данных'}\n\n"
        f"🆔 Merchant ID: <code>{esc(mask(merchant))}</code>\n"
        f"🔑 Секретный ключ: <code>{esc(mask(secret))}</code>\n"
        f"🧾 Способы оплаты:\n{methods}\n\n"
        f"📮 Callback URL для личного кабинета Platega:\n{callback}\n\n"
        "Этот адрес нужно вписать в ЛК Platega, иначе оплата не будет "
        "подтверждаться автоматически.",
        ikb.adm_platega_kb(enabled),
    )


async def callback_screen(message: Message) -> None:
    url = await netinfo.callback_url()
    source = await netinfo.callback_source()
    has_override = bool((await db.get_setting("platega_callback")).strip())

    if url:
        body = f"<code>{esc(url)}</code>\n\nИсточник: {source}"
    else:
        body = (
            "<i>Адрес не задан.</i>\n\n"
            "Нажмите «Определить по IP сервера» — бот сам узнает внешний адрес "
            "машины, на которой запущен. Либо укажите домен вручную."
        )

    await safe_edit(
        message,
        f"📮 <b>Callback URL</b>\n\n{body}\n\n"
        "Скопируйте адрес и вставьте его в ЛК Platega → «Настройки проекта».\n\n"
        "⚠️ Platega принимает только HTTPS с сертификатом от доверенного "
        "центра. Для адреса по IP нужен сертификат на этот IP, для домена — "
        "обычный. Подробности в DEPLOY.md.",
        ikb.adm_callback_kb(has_override),
    )


@router.callback_query(AdmPlategaCB.filter(F.action == "url"))
async def adm_callback(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await callback_screen(call.message)
    await call.answer()


@router.callback_query(AdmPlategaCB.filter(F.action == "url_detect"))
async def adm_callback_detect(call: CallbackQuery) -> None:
    await call.answer("Определяем внешний IP…")
    try:
        ip = await netinfo.detect_public_ip()
    except Exception as exc:
        await call.message.answer(f"❌ Не удалось определить IP: {esc(exc)}")
        return

    if not ip:
        await call.message.answer(
            "❌ Не удалось определить внешний IP сервера.\n\n"
            "Сервисы определения недоступны, либо машина за NAT без публичного "
            "адреса. Укажите домен вручную."
        )
        return

    url = netinfo.compose(ip)
    await db.set_setting("platega_callback", url)
    log.info(f"Callback URL определён по IP сервера: {url}")
    await call.message.answer(
        f"🌐 Внешний адрес сервера: <code>{esc(ip)}</code>\n"
        f"📮 Callback URL: <code>{esc(url)}</code>\n\n"
        "Адрес сохранён. Проверьте доступность и убедитесь, что на этот IP "
        "выпущен сертификат, иначе Platega адрес не примет."
    )
    await callback_screen(call.message)


@router.callback_query(AdmPlategaCB.filter(F.action == "url_manual"))
async def adm_callback_manual(call: CallbackQuery, state: FSMContext) -> None:
    await state.set_state(EditPlatega.value)
    await state.update_data(field="callback")
    await call.message.answer(
        "Отправьте домен или полный адрес.\n\n"
        "Например: <code>shop.example.com</code> или "
        "<code>https://shop.example.com/platega/callback</code>\n\n"
        "Недостающие части бот допишет сам."
    )
    await call.answer()


@router.callback_query(AdmPlategaCB.filter(F.action == "url_reset"))
async def adm_callback_reset(call: CallbackQuery) -> None:
    await db.set_setting("platega_callback", "")
    await callback_screen(call.message)
    await call.answer("Сброшено к значению из .env")


@router.callback_query(AdmPlategaCB.filter(F.action == "url_probe"))
async def adm_callback_probe(call: CallbackQuery) -> None:
    url = await netinfo.callback_url()
    if not url:
        await call.answer("Сначала задайте адрес.", show_alert=True)
        return

    await call.answer("Проверяем…")
    ok, note = await netinfo.probe(url)
    await call.message.answer(f"{'✅' if ok else '❌'} {esc(note)}")


@router.callback_query(AdmPlategaCB.filter(F.action == "open"))
async def adm_platega(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await platega_screen(call.message)
    await call.answer()


@router.callback_query(AdmPlategaCB.filter(F.action == "set"))
async def adm_platega_set(call: CallbackQuery, callback_data: AdmPlategaCB, state: FSMContext) -> None:
    await state.set_state(EditPlatega.value)
    await state.update_data(field=callback_data.value)
    await call.message.answer(PLATEGA_PROMPTS[callback_data.value])
    await call.answer()


@router.message(EditPlatega.value, F.text)
async def adm_platega_save(message: Message, state: FSMContext) -> None:
    data = await state.get_data()
    await state.clear()
    field = data["field"]

    if field == "callback":
        url = netinfo.compose(message.text)
        if not url:
            await message.answer("❌ Пустой адрес. Попробуйте ещё раз.")
            return
        await db.set_setting("platega_callback", url)
        await message.answer(f"✅ Callback URL сохранён:\n<code>{esc(url)}</code>")
        sent = await message.answer("Обновляю раздел…")
        await callback_screen(sent)
        return

    await db.set_setting(f"platega_{field}", message.text.strip())
    await message.answer("✅ Сохранено.")
    sent = await message.answer("Обновляю раздел…")
    await platega_screen(sent)


async def methods_screen(message: Message) -> None:
    enabled = await db.platega_methods()
    await safe_edit(
        message,
        "🧾 <b>Способы оплаты через Platega</b>\n\n"
        f"Сейчас включено: <b>{len(enabled)}</b>\n\n"
        "Отмечайте нужные — покупатель увидит по кнопке на каждый и выберет сам. "
        "Можно включить и карты, и СБП одновременно.\n\n"
        "«Универсальная форма» несовместима с остальными: при ней выбор "
        "происходит уже на странице Platega, а <code>paymentMethod</code> "
        "не передаётся.\n\n"
        "Метод должен быть подключён вашим менеджером в Platega, иначе счёт "
        "по нему не создастся.",
        ikb.adm_platega_methods_kb(platega.METHODS, enabled),
    )


@router.callback_query(AdmPlategaCB.filter(F.action == "methods"))
async def adm_platega_methods(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await methods_screen(call.message)
    await call.answer()


@router.callback_query(AdmPlategaCB.filter(F.action == "method"))
async def adm_platega_method_set(call: CallbackQuery, callback_data: AdmPlategaCB) -> None:
    code = callback_data.value
    enabled = await db.platega_methods()

    if code == "0":
        enabled = [] if enabled == ["0"] else ["0"]
    else:
        enabled = [c for c in enabled if c != "0"]
        enabled = [c for c in enabled if c != code] if code in enabled else enabled + [code]

    if not enabled:
        await call.answer("Хотя бы один способ должен остаться включённым.", show_alert=True)
        return

    await db.set_setting("platega_methods", ",".join(enabled))
    await methods_screen(call.message)
    await call.answer("Сохранено")


@router.callback_query(AdmPlategaCB.filter(F.action == "toggle"))
async def adm_platega_toggle(call: CallbackQuery) -> None:
    enabled = await db.get_setting("platega_enabled") == "1"
    if not enabled:
        merchant, secret = await platega.credentials()
        if not merchant or not secret:
            await call.answer(
                "Сначала укажите Merchant ID и секретный ключ.", show_alert=True
            )
            return
    await db.set_setting("platega_enabled", "0" if enabled else "1")
    await platega_screen(call.message)
    await call.answer("Приём выключен" if enabled else "Приём включён")


@router.callback_query(AdmPlategaCB.filter(F.action == "check"))
async def adm_platega_check(call: CallbackQuery) -> None:
    await call.answer("Проверяем…")
    try:
        ok, note = await platega.check_credentials()
    except platega.PlategaError as exc:
        ok, note = False, str(exc)
    except Exception as exc:
        ok, note = False, f"Сеть недоступна: {exc}"
    await call.message.answer(f"{'✅' if ok else '❌'} {esc(note)}")


@router.callback_query(AdmPlategaCB.filter(F.action == "probe_menu"))
async def adm_platega_probe_menu(call: CallbackQuery) -> None:
    merchant, secret = await platega.credentials()
    if not merchant or not secret:
        await call.answer("Сначала укажите Merchant ID и секретный ключ.", show_alert=True)
        return

    enabled = await db.platega_methods()
    await safe_edit(
        call.message,
        "🧪 <b>Тестовый счёт</b>\n\n"
        "Выберите способ — бот отправит настоящий запрос на 10 ₽ и покажет "
        "тело запроса и сырой ответ Platega.\n\n"
        "Счёт никто не оплатит, он просто истечёт.",
        ikb.adm_probe_kb(platega.METHODS, enabled),
    )
    await call.answer()


@router.callback_query(AdmPlategaCB.filter(F.action == "probe"))
async def adm_platega_probe(call: CallbackQuery, callback_data: AdmPlategaCB, bot: Bot) -> None:
    merchant, secret = await platega.credentials()
    if not merchant or not secret:
        await call.answer("Сначала укажите Merchant ID и секретный ключ.", show_alert=True)
        return

    method = callback_data.value or (await db.platega_methods())[0]
    await call.answer("Отправляем тестовый счёт…")
    me = await bot.me()
    back = f"https://t.me/{me.username}"

    body = await platega.build_body(
        amount=10, description="Тестовый счёт для диагностики",
        payload="0", return_url=back, failed_url=back, method=method,
        user_id=call.from_user.id, username=call.from_user.username or "",
    )

    try:
        status, text = await platega.send_transaction(body)
    except Exception as exc:
        await call.message.answer(
            f"❌ <b>Запрос не ушёл</b>\n\n<code>{esc(exc)}</code>\n\n"
            "Сеть недоступна или адрес Platega не отвечает."
        )
        return

    report = (
        f"🧪 <b>Тестовый счёт Platega</b>\n\n"
        f"<b>Запрос</b>\n"
        f"<code>POST {esc(platega.BASE_URL)}{esc(platega.endpoint_for(body))}</code>\n"
        f"X-MerchantId: <code>{esc(merchant)}</code>\n"
        f"X-Secret: <code>{esc(mask(secret))}</code>\n"
        f"Метод: {esc(platega.METHODS.get(method, method))}\n\n"
        f"<b>Тело</b>\n<code>{esc(json.dumps(body, ensure_ascii=False, indent=2))}</code>\n\n"
        f"<b>Ответ: HTTP {status}</b>\n<code>{esc(text[:2500]) or '(пусто)'}</code>"
    )
    await send_long(call.message, report)

    if status < 400:
        await call.message.answer(
            "✅ Запрос принят. Если в ответе есть <code>redirect</code> — "
            "этот способ оплаты работает, тестовый счёт просто истечёт неоплаченным."
        )
    elif status == 401:
        await call.message.answer(
            "🔑 <b>401 — Platega не приняла ключи.</b>\n\n"
            "Дело не в способе оплаты: Merchant ID или секретный ключ в боте "
            "не совпадают с личным кабинетом. Откройте ЛК Platega → «Настройки "
            "проекта», скопируйте оба значения заново и вставьте их в разделе "
            "выше.\n\n"
            "Секретный ключ показывается в ЛК один раз при создании — если он "
            "утерян, выпустите новый и обновите его здесь."
        )
    else:
        await call.message.answer(
            "Этот ответ и есть то, что просит поддержка Platega — "
            "перешлите им сообщение выше целиком."
        )


LOG_VIEWS = {
    "tail": ("📋 Последние записи", ""),
    "errors": ("⚠️ Ошибки", "[ERROR]"),
    "platega": ("🔌 Записи Platega", "platega"),
}


def human_size(value: int) -> str:
    if value < 1024:
        return f"{value} Б"
    if value < 1024 * 1024:
        return f"{value / 1024:.1f} КБ"
    return f"{value / 1024 / 1024:.1f} МБ"


async def diag_screen(message: Message) -> None:
    stats = await db.sales_stats()
    ready = await db.platega_ready()
    codes = await db.platega_methods()
    url = await netinfo.callback_url()
    db_size = DB_PATH.stat().st_size if DB_PATH.exists() else 0
    errors = len(log.tail(500, "[ERROR]"))

    await safe_edit(
        message,
        "🩺 <b>Диагностика</b>\n\n"
        f"⏱ Бот работает: {log.uptime()}\n"
        f"🗄 База: {human_size(db_size)}\n"
        f"📄 Лог: {human_size(log.file_size())}\n"
        f"⚠️ Ошибок в последних записях: <b>{errors}</b>\n\n"
        f"🔌 Platega: {'✅ включена' if ready else '⚪️ выключена'}\n"
        f"🧾 Способы: {esc(', '.join(platega.METHODS.get(c, c) for c in codes))}\n"
        f"📮 Callback: <code>{esc(url) or 'не задан'}</code>\n\n"
        f"⏳ Ждут подтверждения: <b>{stats['pending']}</b>\n"
        f"🔑 Ключ админки: <code>{esc(read_key())}</code>",
        ikb.adm_diag_kb(),
    )


@router.callback_query(AdmCB.filter(F.section == "diag"))
async def adm_diag(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    await diag_screen(call.message)
    await call.answer()


@router.callback_query(AdmLogCB.filter(F.action.in_(set(LOG_VIEWS))))
async def adm_log_view(call: CallbackQuery, callback_data: AdmLogCB) -> None:
    title, needle = LOG_VIEWS[callback_data.action]
    rows = log.tail(callback_data.lines, needle)

    if not rows:
        body = "<i>записей нет</i>"
    else:
        body = "<code>" + esc("\n".join(rows)) + "</code>"

    await send_long(
        call.message,
        f"{title} (показано: {len(rows)})\n\n{body}",
        ikb.adm_log_kb(callback_data.action, callback_data.lines),
    )
    await call.answer()


@router.callback_query(AdmLogCB.filter(F.action == "file"))
async def adm_log_file(call: CallbackQuery) -> None:
    if not LOG_FILE.exists() or log.file_size() == 0:
        await call.answer("Лог пуст.", show_alert=True)
        return
    await call.answer("Отправляем файл…")
    await call.message.answer_document(
        FSInputFile(LOG_FILE, filename="ordershop-log.txt"),
        caption=f"Полный лог бота, {human_size(log.file_size())}",
    )


@router.callback_query(AdmLogCB.filter(F.action == "ask_clear"))
async def adm_log_ask_clear(call: CallbackQuery) -> None:
    await safe_edit(
        call.message,
        f"🧹 Очистить лог целиком?\n\nСейчас в нём {human_size(log.file_size())}. "
        "История записей будет удалена без возможности восстановления.",
        ikb.adm_clear_log_kb(),
    )
    await call.answer()


@router.callback_query(AdmLogCB.filter(F.action == "clear"))
async def adm_log_clear(call: CallbackQuery) -> None:
    log.clear()
    log.info(f"Лог очищен администратором {call.from_user.id}")
    await diag_screen(call.message)
    await call.answer("Лог очищен")


@router.callback_query(AdmCB.filter(F.section == "stats"))
async def adm_stats(call: CallbackQuery, state: FSMContext) -> None:
    await state.clear()
    stats = await db.sales_stats()

    text = (
        "📊 <b>Статистика продаж</b>\n\n"
        f"✅ Подтверждено: <b>{stats['confirmed']}</b>\n"
        f"⏳ Ждут подтверждения: <b>{stats['pending']}</b>\n"
        f"❌ Отклонено: <b>{stats['rejected']}</b>\n"
        f"💰 Выручка: <b>{money(stats['revenue'])}</b>\n"
    )

    text += "\n<b>По способам оплаты:</b>\n"
    if stats["by_method"]:
        for row in stats["by_method"]:
            name = db.method_name(row["method"])
            text += f"• {name}: {row['cnt']} шт. на {money(row['sum'])}\n"
    else:
        text += "<i>продаж пока нет</i>\n"

    if stats["top"]:
        text += "\n<b>Топ товаров:</b>\n"
        for row in stats["top"]:
            text += f"• {esc(row['product_title'])} — {row['cnt']} шт. на {money(row['sum'])}\n"

    if stats["last"]:
        text += "\n<b>Последние продажи:</b>\n"
        for row in stats["last"]:
            name = f"@{row['username']}" if row["username"] else f"id{row['user_id']}"
            method = db.method_name(row["method"])
            text += (
                f"• #{row['id']} {esc(row['product_title'])} — {money(row['price'])} "
                f"({method}) · {name}\n"
            )

    await safe_edit(call.message, text, ikb.back_to_menu_kb())
    await call.answer()
