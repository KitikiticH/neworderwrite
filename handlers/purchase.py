from aiogram import Bot, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery

from callbacks import BuyCB, CancelOrderCB, CheckPayCB, MethodCB, ModerCB, PaidCB
from database import db
from delivery import deliver, notify_admins, reject
from keyboards import inline as ikb
from logger import log
from payments import platega
from utils import esc, money, safe_edit

router = Router()

PAY_KEYS = {"card": "pay_card", "sbp": "pay_sbp", "crypto": "pay_crypto"}


@router.callback_query(BuyCB.filter())
async def start_purchase(call: CallbackQuery, callback_data: BuyCB) -> None:
    product = await db.get_product(callback_data.product_id)
    if product is None or not product["is_active"]:
        await call.answer("Товар уже недоступен.", show_alert=True)
        return
    if product["ptype"] != "infinite" and product["stock"] <= 0:
        await call.answer("Товар закончился.", show_alert=True)
        return

    methods = await db.payment_methods()
    if not methods:
        await call.answer(
            "Приём оплаты пока не настроен. Напишите в тех. поддержку.", show_alert=True
        )
        return

    await db.upsert_user(call.from_user.id, call.from_user.username, call.from_user.full_name)
    user = await db.get_user(call.from_user.id)
    order_id = await db.create_order(user["id"], product)

    await call.message.edit_text(
        f"🧾 <b>Заказ #{order_id}</b>\n\n"
        f"🛍 Товар: <b>{esc(product['title'])}</b>\n"
        f"💰 К оплате: <b>{money(product['price'])}</b>\n\n"
        "Выберите способ оплаты:",
        reply_markup=ikb.methods_kb(order_id, methods),
    )
    await call.answer()


@router.callback_query(MethodCB.filter())
async def pick_method(call: CallbackQuery, callback_data: MethodCB, bot: Bot) -> None:
    order = await db.get_order(callback_data.order_id)
    if order is None or order["tg_id"] != call.from_user.id:
        await call.answer("Заказ не найден.", show_alert=True)
        return
    if order["status"] not in {"new", "awaiting"}:
        await call.answer("По этому заказу уже идёт проверка.", show_alert=True)
        return

    if callback_data.method.startswith("api"):
        await start_platega(call, order, bot, callback_data.method.removeprefix("api"))
        return

    requisites = await db.get_setting(PAY_KEYS[callback_data.method])
    await db.set_order_method(order["id"], callback_data.method)

    await call.message.edit_text(
        f"🧾 <b>Заказ #{order['id']}</b>\n\n"
        f"🛍 Товар: <b>{esc(order['product_title'])}</b>\n"
        f"💰 Сумма: <b>{money(order['price'])}</b>\n"
        f"💳 Способ: <b>{db.method_name(callback_data.method)}</b>\n\n"
        f"📋 <b>Реквизиты для перевода:</b>\n<code>{esc(requisites)}</code>\n\n"
        "После перевода нажмите «Я оплатил» — администратор проверит платёж "
        "и выдаст товар вручную.",
        reply_markup=ikb.paid_kb(order["id"]),
    )
    await call.answer()


async def start_platega(call: CallbackQuery, order, bot: Bot, method: str = "") -> None:
    await call.answer("Создаём счёт…")
    me = await bot.me()
    back = f"https://t.me/{me.username}"

    try:
        result = await platega.create_transaction(
            amount=order["price"],
            description=f"Заказ #{order['id']}: {order['product_title']}",
            payload=str(order["id"]),
            return_url=back,
            failed_url=back,
            method=method,
            user_id=order["tg_id"],
            username=order["username"] or "",
        )
    except platega.PlategaError as exc:
        log.error(f"Platega: не удалось создать счёт по заказу #{order['id']}: {exc}")
        await safe_edit(
            call.message,
            "⚠️ Не удалось создать счёт на оплату.\n\n"
            "Выберите другой способ или напишите в тех. поддержку.",
            ikb.methods_kb(order["id"], await db.payment_methods()),
        )
        return

    transaction_id = str(result.get("transactionId") or "")
    await db.set_order_platega(order["id"], transaction_id, f"api{method}" if method else "api")
    log.info(f"Platega: заказ #{order['id']} → транзакция {transaction_id}")

    expires = result.get("expiresIn")
    tail = f"\n⏱ Ссылка действует {expires}" if expires else ""

    await call.message.edit_text(
        f"🧾 <b>Заказ #{order['id']}</b>\n\n"
        f"🛍 Товар: <b>{esc(order['product_title'])}</b>\n"
        f"💰 Сумма: <b>{money(order['price'])}</b>\n"
        f"💳 Способ: <b>{db.method_name(f'api{method}' if method else 'api')}</b>{tail}\n\n"
        "Нажмите «Перейти к оплате», оплатите счёт — товар придёт сюда "
        "автоматически сразу после подтверждения платежа.",
        reply_markup=ikb.platega_kb(order["id"], platega.payment_link(result)),
    )


@router.callback_query(CheckPayCB.filter())
async def check_payment(call: CallbackQuery, callback_data: CheckPayCB, bot: Bot) -> None:
    order = await db.get_order(callback_data.order_id)
    if order is None or order["tg_id"] != call.from_user.id:
        await call.answer("Заказ не найден.", show_alert=True)
        return
    if order["status"] == "confirmed":
        await call.answer("Заказ уже оплачен и выдан.", show_alert=True)
        return
    if not order["platega_id"]:
        await call.answer("По заказу нет счёта в платёжной системе.", show_alert=True)
        return

    try:
        info = await platega.get_transaction(order["platega_id"])
    except platega.PlategaError as exc:
        await call.answer(f"Не удалось проверить: {exc}", show_alert=True)
        return

    status = str(info.get("status") or "").upper()

    if status == platega.STATUS_CONFIRMED:
        ok, error = await deliver(bot, order["id"])
        if ok:
            username = f"@{order['username']}" if order["username"] else esc(order["full_name"])
            await notify_admins(
                bot,
                f"💰 <b>Оплата через Platega подтверждена</b>\n\n"
                f"Заказ #{order['id']}, покупатель {username}\n"
                f"🛍 {esc(order['product_title'])}\n"
                f"💵 {money(order['price'])}\n\n"
                "Товар выдан автоматически.",
            )
            await call.answer("Оплата найдена")
        else:
            await call.answer(error, show_alert=True)
    elif status in {platega.STATUS_CANCELED, platega.STATUS_CHARGEBACKED}:
        await reject(bot, order["id"], "Платёжная система сообщила об отмене платежа.")
        await call.answer("Платёж отменён платёжной системой.", show_alert=True)
    else:
        await call.answer("Оплата пока не поступила. Попробуйте через минуту.", show_alert=True)


@router.callback_query(PaidCB.filter())
async def claim_paid(call: CallbackQuery, callback_data: PaidCB, bot: Bot) -> None:
    order = await db.get_order(callback_data.order_id)
    if order is None or order["tg_id"] != call.from_user.id:
        await call.answer("Заказ не найден.", show_alert=True)
        return
    if order["status"] != "awaiting":
        await call.answer("Заявка уже отправлена администратору.", show_alert=True)
        return

    await db.set_order_status(order["id"], "pending")

    username = f"@{order['username']}" if order["username"] else esc(order["full_name"])
    await notify_admins(
        bot,
        f"💸 <b>Новая оплата — заказ #{order['id']}</b>\n\n"
        f"Покупатель {username} оплатил <b>{esc(order['product_title'])}</b> "
        f"за <b>{money(order['price'])}</b>. Подтвердите оплату.\n\n"
        f"💳 Способ: {db.method_name(order['method'])}\n"
        f"🆔 ID покупателя: <code>{order['tg_id']}</code>",
        ikb.moderation_kb(order["id"]),
    )

    await call.message.edit_text(
        f"⏳ <b>Заказ #{order['id']} отправлен на проверку.</b>\n\n"
        f"🛍 {esc(order['product_title'])}\n"
        f"💰 {money(order['price'])}\n\n"
        "Как только администратор подтвердит оплату, товар придёт сюда автоматически."
    )
    await call.answer("Заявка отправлена администратору")
    log.info(f"Заказ #{order['id']} ожидает подтверждения")


@router.callback_query(CancelOrderCB.filter())
async def cancel_order(call: CallbackQuery, callback_data: CancelOrderCB) -> None:
    order = await db.get_order(callback_data.order_id)
    if order is None or order["tg_id"] != call.from_user.id:
        await call.answer("Заказ не найден.", show_alert=True)
        return
    if order["status"] not in {"new", "awaiting"}:
        await call.answer("Этот заказ уже нельзя отменить.", show_alert=True)
        return

    await db.set_order_status(order["id"], "canceled")
    await call.message.edit_text(f"✖️ Заказ #{order['id']} отменён.")
    await call.answer()


@router.callback_query(ModerCB.filter())
async def moderate(call: CallbackQuery, callback_data: ModerCB, bot: Bot) -> None:
    if not await db.has_admin_rights(call.from_user.id):
        await call.answer("Недостаточно прав.", show_alert=True)
        return

    order = await db.get_order(callback_data.order_id)
    if order is None:
        await call.answer("Заказ не найден.", show_alert=True)
        return
    if order["status"] != "pending":
        await call.answer(f"Заказ уже обработан ({order['status']}).", show_alert=True)
        return

    username = f"@{order['username']}" if order["username"] else esc(order["full_name"])

    if callback_data.action == "ok":
        ok, error = await deliver(bot, order["id"])
        if not ok:
            await call.answer(error, show_alert=True)
            return
        result = f"✅ Оплата подтверждена, товар выдан покупателю {username}."
    else:
        await reject(bot, order["id"])
        result = f"❌ Оплата отклонена, покупатель {username} уведомлён."

    try:
        await call.message.edit_text(f"{call.message.html_text}\n\n<b>{result}</b>")
    except TelegramBadRequest:
        await call.message.answer(result)
    await call.answer()
