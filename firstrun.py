import asyncio
import re
import sys

import aiohttp
from colorama import Fore as F

from config import BASE_DIR
from utils import http_session

ENV_FILE = BASE_DIR / ".env"
TOKEN_PATTERN = re.compile(r"^\d{6,}:[A-Za-z0-9_-]{30,}$")
ADMINS_PATTERN = re.compile(r"^\d+(,\d+)*$")
API = "https://api.telegram.org"
TIMEOUT = aiohttp.ClientTimeout(total=15)


def interactive() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


def read_env_value(key: str) -> str:
    if not ENV_FILE.exists():
        return ""
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith(f"{key}="):
            return line.split("=", 1)[1].strip().strip("'\"")
    return ""


def mask(value: str) -> str:
    if not value:
        return "не задан"
    head, _, tail = value.partition(":")
    return f"{head}:{tail[:4]}…{tail[-4:]}" if len(tail) > 10 else f"{head}:…"


def update_env(values: dict) -> None:
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines() if ENV_FILE.exists() else []

    for key, value in values.items():
        line = f"{key}={value}"
        for i, existing in enumerate(lines):
            if existing.strip().startswith(f"{key}="):
                lines[i] = line
                break
        else:
            lines.append(line)

    ENV_FILE.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
    try:
        ENV_FILE.chmod(0o600)
    except OSError:
        pass


async def ask(prompt: str) -> str:
    return (await asyncio.to_thread(input, prompt)).strip()


async def verify(token: str) -> tuple[bool, str]:
    try:
        async with http_session(TIMEOUT) as session:
            async with session.get(f"{API}/bot{token}/getMe") as resp:
                data = await resp.json(content_type=None)
    except Exception as exc:
        return False, f"нет связи с Telegram ({exc})"

    if not data.get("ok"):
        return False, data.get("description", "токен отклонён Telegram")
    return True, data.get("result", {}).get("username", "")


def refuse() -> None:
    print(
        f"\n{F.RED}Токен бота не задан, а запросить его негде: "
        f"консоль недоступна.{F.RESET}\n\n"
        "Так бывает при запуске службой systemd. Настройте бота один раз "
        "вручную:\n\n"
        f"    cd {BASE_DIR}\n"
        "    sudo -u ordershop venv/bin/python main.py\n\n"
        "Мастер спросит токен и запишет его в .env. После этого запускайте "
        "как обычно:\n\n"
        "    sudo systemctl start ordershop\n\n"
        f"Либо впишите TOKEN в {ENV_FILE} самостоятельно.\n",
        file=sys.stderr,
    )


async def ask_token(header: str) -> str:
    print(f"\n{F.CYAN}{header}{F.RESET}")
    print("─" * 48)
    print("Токен выдаёт @BotFather в Telegram: /newbot или /mybots.\n")

    while True:
        try:
            token = (await ask("Токен бота: ")).strip("'\"")
        except (EOFError, KeyboardInterrupt):
            print("\nОтменено.")
            sys.exit(1)

        if not token:
            continue
        if not TOKEN_PATTERN.match(token):
            print(f"  {F.RED}Не похоже на токен.{F.RESET} "
                  f"Ожидается вид 1234567890:AAE...\n")
            continue

        print("  Проверяем в Telegram…")
        ok, note = await verify(token)
        if ok:
            print(f"  {F.GREEN}Токен принят, бот @{note}{F.RESET}\n")
            return token
        print(f"  {F.RED}{note}{F.RESET}\n")


async def change() -> int:
    if not interactive():
        refuse()
        return 1

    current = read_env_value("TOKEN")
    print(f"\n{F.CYAN}Смена токена бота{F.RESET}")
    print("─" * 48)
    print(f"Текущий токен: {mask(current)}")

    token = await ask_token("Введите новый токен")
    update_env({"TOKEN": token})

    print(f"{F.GREEN}Токен обновлён в {ENV_FILE}{F.RESET}")
    print("Перезапустите бота, чтобы изменения вступили в силу.")
    print("─" * 48 + "\n")
    return 0


async def run() -> str:
    if not interactive():
        refuse()
        sys.exit(1)

    token = await ask_token("Первоначальная настройка Order Shop")

    print("ID администратора — страховка на случай потери базы.")
    print("Узнать свой ID: @userinfobot. Можно пропустить, нажав Enter.\n")

    admins = ""
    while True:
        try:
            admins = (await ask("Telegram ID администратора: ")).replace(" ", "")
        except (EOFError, KeyboardInterrupt):
            admins = ""
            break
        if not admins or ADMINS_PATTERN.match(admins):
            break
        print(f"  {F.RED}Только цифры, несколько ID — через запятую.{F.RESET}\n")

    update_env({"TOKEN": token, "ADMINS": admins})

    print(f"\n{F.GREEN}Настройки записаны в {ENV_FILE}{F.RESET}")
    print("Повторно мастер не запустится — токен уже сохранён.")
    print("─" * 48 + "\n")
    return token


if __name__ == "__main__":
    sys.exit(asyncio.run(change()))
