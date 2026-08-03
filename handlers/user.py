from aiogram import F, Router
from aiogram.filters import CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from callbacks import CatCB, GameCB, NavCB, OrderInfoCB, ProdCB
from database import db
from keyboards import inline as ikb
from keyboards.reply import (
    BTN_CABINET, BTN_CATALOG, BTN_RULES, BTN_SUPPORT, main_menu,
)
from logger import log
from utils import esc, money

router = Router()


async def register(message: Message) -> None:
    user = message.from_user
    known = await db.get_user(user.id)
    await db.upsert_user(user.id, user.username, user.full_name)
    if known is None:
        nick = f"@{user.username}" if user.username else "без ника"
        log.info(f"Новый пользователь: {user.full_name} ({nick}, {user.id})")


@router.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext) -> None:
    await state.clear()
    await register(message)
    await message.answer(
        f"👋 Привет, <b>{esc(message.from_user.first_name)}</b>!\n\n"
        "Это магазин игровых товаров. Выберите раздел в меню ниже.",
        reply_markup=main_menu(await db.has_admin_rights(message.from_user.id)),
    )


@router.message(F.text == BTN_CATALOG)
async def catalog(message: Message, state: FSMContext) -> None:
    await state.clear()
    await register(message)
    games = await db.get_games()
    if not games:
        await message.answer("🕹 Каталог пока пуст — администратор ещё не добавил игры.")
        return
    await message.answer(
        "🎮 <b>Выберите игру</b>, в которой хотите совершить покупку:",
        reply_markup=ikb.games_kb(games),
    )


async def show_categories(target: Message, game_id: int) -> None:
    game = await db.get_game(game_id)
    if game is None:
        await target.edit_text("Игра больше не доступна.")
        return
    categories = await db.get_categories(game_id)
    if not categories:
        await target.edit_text(
            f"🎮 <b>{esc(game['title'])}</b>\n\nВ этой игре пока нет категорий товаров.",
            reply_markup=ikb.categories_kb([], game_id),
        )
        return
    await target.edit_text(
        f"🎮 <b>{esc(game['title'])}</b>\n\nВыберите категорию товаров:",
        reply_markup=ikb.categories_kb(categories, game_id),
    )


async def show_products(target: Message, cat_id: int) -> None:
    category = await db.get_category(cat_id)
    if category is None:
        await target.edit_text("Категория больше не доступна.")
        return
    products = await db.get_products(cat_id, only_active=True)
    header = (
        f"🎮 <b>{esc(category['game_title'])}</b> → 📂 <b>{esc(category['title'])}</b>"
    )
    if not products:
        await target.edit_text(
            f"{header}\n\nВ этой категории пока нет товаров в наличии.",
            reply_markup=ikb.products_kb([], category["game_id"]),
        )
        return
    await target.edit_text(
        f"{header}\n\nВыберите товар:",
        reply_markup=ikb.products_kb(products, category["game_id"]),
    )


@router.callback_query(GameCB.filter())
async def pick_game(call: CallbackQuery, callback_data: GameCB) -> None:
    await show_categories(call.message, callback_data.id)
    await call.answer()


@router.callback_query(CatCB.filter())
async def pick_category(call: CallbackQuery, callback_data: CatCB) -> None:
    await show_products(call.message, callback_data.id)
    await call.answer()


@router.callback_query(ProdCB.filter())
async def pick_product(call: CallbackQuery, callback_data: ProdCB) -> None:
    product = await db.get_product(callback_data.id)
    if product is None or not product["is_active"]:
        await call.answer("Товар уже недоступен.", show_alert=True)
        return

    if product["ptype"] == "infinite":
        stock = "♾ всегда в наличии"
    else:
        stock = f"в наличии: {product['stock']} шт."

    await call.message.edit_text(
        f"🛍 <b>{esc(product['title'])}</b>\n\n"
        f"{esc(product['description']) or '<i>Без описания</i>'}\n\n"
        f"🎮 Игра: {esc(product['game_title'])}\n"
        f"📂 Категория: {esc(product['category_title'])}\n"
        f"📦 Наличие: {stock}\n"
        f"💰 Цена: <b>{money(product['price'])}</b>",
        reply_markup=ikb.product_kb(product),
    )
    await call.answer()


@router.callback_query(NavCB.filter())
async def navigate(call: CallbackQuery, callback_data: NavCB) -> None:
    if callback_data.to == "games":
        games = await db.get_games()
        await call.message.edit_text(
            "🎮 <b>Выберите игру</b>, в которой хотите совершить покупку:",
            reply_markup=ikb.games_kb(games),
        )
    elif callback_data.to == "cats":
        await show_categories(call.message, callback_data.id)
    elif callback_data.to == "prods":
        await show_products(call.message, callback_data.id)
    await call.answer()


def cabinet_text(stats: dict, orders) -> str:
    text = (
        "👤 <b>Мой кабинет</b>\n\n"
        f"🧾 Всего заказов: <b>{stats['total']}</b>\n"
        f"✅ Успешных покупок: <b>{stats['confirmed']}</b>\n"
        f"⏳ Ожидают подтверждения: <b>{stats['pending']}</b>\n"
        f"❌ Отклонённых: <b>{stats['rejected']}</b>\n"
        f"💰 Потрачено всего: <b>{money(stats['spent'])}</b>"
    )
    if orders:
        text += "\n\n👇 Нажмите на покупку, чтобы посмотреть подробности."
    else:
        text += "\n\nПокупок пока нет — загляните в каталог."
    return text


@router.message(F.text == BTN_CABINET)
async def cabinet(message: Message, state: FSMContext) -> None:
    await state.clear()
    await register(message)
    stats = await db.user_stats(message.from_user.id)
    orders = await db.user_orders(message.from_user.id, "confirmed")
    await message.answer(cabinet_text(stats, orders), reply_markup=ikb.cabinet_kb(orders))


@router.callback_query(OrderInfoCB.filter())
async def order_info(call: CallbackQuery, callback_data: OrderInfoCB) -> None:
    if callback_data.order_id == 0:
        stats = await db.user_stats(call.from_user.id)
        orders = await db.user_orders(call.from_user.id, "confirmed")
        await call.message.edit_text(
            cabinet_text(stats, orders), reply_markup=ikb.cabinet_kb(orders)
        )
        await call.answer()
        return

    order = await db.get_order(callback_data.order_id)
    if order is None or order["tg_id"] != call.from_user.id:
        await call.answer("Заказ не найден.", show_alert=True)
        return

    await call.message.edit_text(
        f"🧾 <b>Заказ #{order['id']}</b>\n\n"
        f"🛍 Товар: <b>{esc(order['product_title'])}</b>\n"
        f"🎮 Игра: {esc(order['game_title'])}\n"
        f"📂 Категория: {esc(order['category_title'])}\n"
        f"💰 Сумма: <b>{money(order['price'])}</b>\n"
        f"💳 Способ оплаты: {db.method_name(order['method'])}\n"
        f"📅 Оформлен: {order['created_at']}\n"
        f"✅ Выдан: {order['closed_at'] or '—'}\n\n"
        f"📤 <b>Ваш товар:</b>\n<code>{esc(order['content']) or '—'}</code>",
        reply_markup=ikb.order_back_kb(),
    )
    await call.answer()


@router.message(F.text == BTN_RULES)
async def rules(message: Message, state: FSMContext) -> None:
    await state.clear()
    await register(message)
    text = await db.get_setting("rules")
    await message.answer(f"📜 <b>Правила использования бота</b>\n\n{esc(text)}")


@router.message(F.text == BTN_SUPPORT)
async def support(message: Message, state: FSMContext) -> None:
    await state.clear()
    await register(message)
    text = await db.get_setting("support")
    await message.answer(f"🛟 <b>Тех. поддержка</b>\n\n{esc(text)}")


fallback_router = Router()


@fallback_router.message(StateFilter(None), F.text)
async def fallback(message: Message) -> None:
    await register(message)
    await message.answer(
        "Не понимаю эту команду. Воспользуйтесь меню ниже.",
        reply_markup=main_menu(await db.has_admin_rights(message.from_user.id)),
    )
