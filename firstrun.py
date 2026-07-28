import asyncio
import re
import sys

import aiohttp
from colorama import Fore as F

from config import BASE_DIR

ENV_FILE = BASE_DIR / ".env"
TOKEN_PATTERN = re.compile(r"^\d{6,}:[A-Za-z0-9_-]{30,}$")
ADMINS_PATTERN = re.compile(r"^\d+(,\d+)*$")
API = "https://api.telegram.org"
TIMEOUT = aiohttp.ClientTimeout(total=15)


def interactive() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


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
        async with aiohttp.ClientSession(timeout=TIMEOUT) as session:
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


async def run() -> str:
    if not interactive():
        refuse()
        sys.exit(1)

    print(f"\n{F.CYAN}Первоначальная настройка Order Shop{F.RESET}")
    print("─" * 48)
    print("Токен выдаёт @BotFather в Telegram: /newbot или /mybots.\n")

    token = ""
    while True:
        try:
            token = (await ask("Токен бота: ")).strip("'\"")
        except (EOFError, KeyboardInterrupt):
            print("\nНастройка прервана.")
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
            break
        print(f"  {F.RED}{note}{F.RESET}\n")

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
