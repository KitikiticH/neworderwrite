from datetime import datetime

from colorama import Fore as F

from config import LOG_FILE


def date() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def write(text: str, color: str = F.WHITE) -> None:
    stamp = date()
    print(f"{F.LIGHTBLACK_EX}{stamp}{F.MAGENTA} > {color}{text}{F.RESET}")

    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"{stamp} > {text}\n")


def start() -> None:
    write("Бот успешно инициализирован и запущен", F.GREEN)


def info(text: str) -> None:
    write(text, F.CYAN)


def success(text: str) -> None:
    write(text, F.GREEN)


def error(text: str) -> None:
    write(text, F.RED)
