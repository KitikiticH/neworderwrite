import secrets

from aiohttp import web

from config import WEBHOOK_BIND, WEBHOOK_PATH, WEBHOOK_PORT
from database import db
from delivery import deliver, notify_admins, reject
from logger import log
from payments import platega
from utils import esc, money


def _same(left: str, right: str) -> bool:
    return secrets.compare_digest(left.strip().encode(), right.strip().encode())


async def _authorized(request: web.Request) -> bool:
    merchant, secret = await platega.credentials()
    if not merchant or not secret:
        return False
    headers = request.headers
    got_merchant = headers.get("X-MerchantId") or headers.get("x-merchantid") or ""
    got_secret = headers.get("X-Secret") or headers.get("x-secret") or ""
    return _same(got_merchant, merchant) and _same(got_secret, secret)


async def handle_callback(request: web.Request) -> web.Response:
    raw = await request.text()

    if not raw.strip():
        log.info("Platega: проверочный пустой POST на callback URL")
        return web.Response(text="OK")

    if not await _authorized(request):
        log.error("Platega: callback с неверной парой X-MerchantId/X-Secret")
        return web.Response(status=401, text="Unauthorized")

    try:
        data = await request.json()
    except Exception:
        log.error(f"Platega: callback с некорректным JSON: {raw[:200]}")
        return web.Response(text="OK")

    transaction_id = str(data.get("id") or "")
    status = str(data.get("status") or "").upper()
    payload = str(data.get("payload") or "")
    amount = data.get("amount")

    log.info(f"Platega: callback {transaction_id} → {status}")

    order = None
    if transaction_id:
        order = await db.get_order_by_platega(transaction_id)
    if order is None and payload.isdigit():
        order = await db.get_order(int(payload))

    if order is None:
        log.error(f"Platega: заказ для транзакции {transaction_id} не найден")
        return web.Response(text="OK")

    if order["status"] in {"confirmed", "rejected", "canceled"}:
        log.info(f"Platega: заказ #{order['id']} уже закрыт, дубликат пропущен")
        return web.Response(text="OK")

    bot = request.app["bot"]

    if status == platega.STATUS_CONFIRMED:
        if amount is not None and float(amount) + 0.01 < float(order["price"]):
            log.error(
                f"Platega: заказ #{order['id']} оплачен на {amount}, "
                f"ожидалось {order['price']} — выдача остановлена"
            )
            await notify_admins(
                bot,
                f"⚠️ <b>Недоплата по заказу #{order['id']}</b>\n\n"
                f"🛍 {esc(order['product_title'])}\n"
                f"Ожидалось: {money(order['price'])}\n"
                f"Поступило: {money(amount)}\n\n"
                "Товар не выдан. Разберитесь вручную.",
            )
            return web.Response(text="OK")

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
        else:
            await notify_admins(
                bot,
                f"⚠️ <b>Платёж по заказу #{order['id']} прошёл, но товар не выдан</b>\n\n"
                f"Причина: {esc(error)}\n"
                f"Покупатель ждёт — свяжитесь с ним.",
            )

    elif status in {platega.STATUS_CANCELED, platega.STATUS_CHARGEBACKED}:
        await reject(bot, order["id"], "Платёжная система сообщила об отмене платежа.")

    return web.Response(text="OK")


async def health(request: web.Request) -> web.Response:
    return web.Response(text="OK")


def build_app(bot) -> web.Application:
    app = web.Application()
    app["bot"] = bot
    app.router.add_post(WEBHOOK_PATH, handle_callback)
    app.router.add_get("/health", health)
    return app


async def start(bot) -> web.AppRunner:
    runner = web.AppRunner(build_app(bot))
    await runner.setup()
    site = web.TCPSite(runner, WEBHOOK_BIND, WEBHOOK_PORT)
    await site.start()
    log.info(f"Приём вебхуков Platega: {WEBHOOK_BIND}:{WEBHOOK_PORT}{WEBHOOK_PATH}")
    return runner
