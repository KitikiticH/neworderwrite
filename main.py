import asyncio

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import BotCommand

import firstrun
import netinfo
from config import TOKEN
from database import db
from delivery import notify_admins
from handlers.routes import router
from logger import log
from payments import webhook
from utils import esc, read_key

dp = Dispatcher(storage=MemoryStorage())
dp.include_router(router)


async def set_commands(bot: Bot) -> None:
    await bot.set_my_commands([
        BotCommand(command="start", description="Главное меню"),
    ])


async def announce_callback(bot: Bot) -> None:
    url, source = await netinfo.resolve_callback_url()

    if not url:
        log.error("Callback URL не определён — Platega не подтвердит оплату сама")
        await notify_admins(
            bot,
            "🚀 <b>Бот запущен</b>\n\n"
            "📮 Callback URL не определён — автоподтверждение оплаты через "
            "Platega работать не будет.\n\n"
            "Запустите <code>Tunnel.bat</code> и перезапустите бота, либо "
            "укажите адрес вручную: «Реквизиты оплаты» → Platega → Callback URL.",
        )
        return

    log.success(f"Callback URL: {url}")
    log.info(f"Источник адреса: {source}")

    ok, note = await netinfo.probe(url)
    log.info(f"Доступность снаружи: {note}")

    status = "✅ отвечает снаружи" if ok else f"⚠️ {esc(note)}"
    await notify_admins(
        bot,
        "🚀 <b>Бот запущен</b>\n\n"
        f"📮 <b>Callback URL:</b>\n<code>{esc(url)}</code>\n\n"
        f"Источник: {esc(source)}\n"
        f"Проверка: {status}\n\n"
        "Этот адрес должен быть вписан в ЛК Platega → «Настройки проекта» → "
        "Callback URL. Если он изменился с прошлого запуска — обновите его там.",
    )


async def main() -> None:
    token = TOKEN or await firstrun.run()
    bot = Bot(token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))

    await db.init()
    log.info(f"Ключ админ-панели: {read_key()}  (файл adm-key.txt)")
    await set_commands(bot)

    runner = await webhook.start(bot)
    await announce_callback(bot)

    log.start()

    try:
        await dp.start_polling(bot)
    finally:
        await runner.cleanup()
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info("Бот остановлен")
