from datetime import datetime

from colorama import Fore as F
from colorama import just_fix_windows_console

from config import LOG_FILE

just_fix_windows_console()

STARTED_AT = datetime.now()
TAIL_BYTES = 262144


def date() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def write(text: str, color: str = F.WHITE, level: str = "INFO") -> None:
    stamp = date()
    print(f"{F.LIGHTBLACK_EX}{stamp}{F.MAGENTA} > {color}{text}{F.RESET}")

    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(f"{stamp} [{level}] {text}\n")


def start() -> None:
    write("Бот успешно инициализирован и запущен", F.GREEN, "OK")


def info(text: str) -> None:
    write(text, F.CYAN, "INFO")


def success(text: str) -> None:
    write(text, F.GREEN, "OK")


def error(text: str) -> None:
    write(text, F.RED, "ERROR")


def tail(lines: int = 30, needle: str = "") -> list[str]:
    if not LOG_FILE.exists():
        return []

    size = LOG_FILE.stat().st_size
    with open(LOG_FILE, "rb") as f:
        if size > TAIL_BYTES:
            f.seek(size - TAIL_BYTES)
        chunk = f.read()

    rows = chunk.decode("utf-8", errors="replace").splitlines()
    if size > TAIL_BYTES and rows:
        rows = rows[1:]

    rows = [r for r in rows if r.strip()]
    if needle:
        rows = [r for r in rows if needle.lower() in r.lower()]
    return rows[-lines:]


def file_size() -> int:
    return LOG_FILE.stat().st_size if LOG_FILE.exists() else 0


def clear() -> None:
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    LOG_FILE.write_text("", encoding="utf-8")


def uptime() -> str:
    delta = datetime.now() - STARTED_AT
    days, rest = divmod(int(delta.total_seconds()), 86400)
    hours, rest = divmod(rest, 3600)
    minutes = rest // 60
    if days:
        return f"{days} д. {hours} ч. {minutes} мин."
    if hours:
        return f"{hours} ч. {minutes} мин."
    return f"{minutes} мин."
