from aiogram import Bot

from config import ADMINS
from database import db
from logger import log
from utils import esc, money


async def notify_admins(bot: Bot, text: str, markup=None) -> None:
    targets = set(await db.admin_ids()) | ADMINS
    for admin_id in targets:
        try:
            await bot.send_message(admin_id, text, reply_markup=markup)
        except Exception as exc:
            log.error(f"Не доставлено админу {admin_id}: {exc}")


async def deliver(bot: Bot, order_id: int) -> tuple[bool, str]:
    order = await db.get_order(order_id)
    if order is None:
        return False, "Заказ не найден."
    if order["status"] == "confirmed":
        return False, "Заказ уже выдан."

    product = await db.get_product(order["product_id"]) if order["product_id"] else None
    if product is None:
        return False, "Товар удалён из базы — выдать нечего."
    content = await db.take_unit(product["id"], order_id)
    if content is None:
        return False, "Товар закончился, выдать нечего."

    await db.set_order_status(order_id, "confirmed", content=content)
    await bot.send_message(
        order["tg_id"],
        f"✅ <b>Оплата заказа #{order['id']} подтверждена!</b>\n\n"
        f"🛍 {esc(order['product_title'])}\n"
        f"💰 {money(order['price'])}\n\n"
        f"📤 <b>Ваш товар:</b>\n<code>{esc(content)}</code>\n\n"
        "Спасибо за покупку! Заказ сохранён в разделе «Мой кабинет».",
    )
    log.success(f"Заказ #{order_id} подтверждён, товар выдан")
    return True, ""


async def reject(bot: Bot, order_id: int, reason: str = "") -> None:
    order = await db.get_order(order_id)
    if order is None or order["status"] in {"confirmed", "rejected"}:
        return

    await db.set_order_status(order_id, "rejected")
    tail = f"\n\n{esc(reason)}" if reason else ""
    await bot.send_message(
        order["tg_id"],
        f"❌ <b>Оплата заказа #{order['id']} отклонена.</b>\n\n"
        f"🛍 {esc(order['product_title'])}\n"
        f"💰 {money(order['price'])}{tail}\n\n"
        "Если это ошибка — напишите в тех. поддержку.",
    )
    log.info(f"Заказ #{order_id} отклонён")
