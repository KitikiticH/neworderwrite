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
from handlers.routes import router
from logger import log
from payments import webhook
from utils import read_key

dp = Dispatcher(storage=MemoryStorage())
dp.include_router(router)


async def set_commands(bot: Bot) -> None:
    await bot.set_my_commands([
        BotCommand(command="start", description="Главное меню"),
    ])


async def main() -> None:
    token = TOKEN or await firstrun.run()
    bot = Bot(token, default=DefaultBotProperties(parse_mode=ParseMode.HTML))

    await db.init()
    log.info(f"Ключ админ-панели: {read_key()}  (файл adm-key.txt)")
    await set_commands(bot)

    runner = await webhook.start(bot)
    callback = await netinfo.callback_url()
    if callback:
        log.info(f"Callback URL для ЛК Platega: {callback}")
    else:
        log.error("Callback URL не задан — Platega не сможет подтверждать оплату")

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
