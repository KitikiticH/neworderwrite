import secrets
import ssl
import string
from html import escape

import aiohttp
import certifi
from aiogram.exceptions import TelegramBadRequest

from config import ADM_KEY_FILE, CURRENCY


async def safe_edit(message, text: str, markup=None) -> None:
    try:
        await message.edit_text(text, reply_markup=markup)
    except TelegramBadRequest as exc:
        if "message is not modified" not in str(exc):
            raise

SSL_CONTEXT = ssl.create_default_context(cafile=certifi.where())


def http_session(timeout: aiohttp.ClientTimeout) -> aiohttp.ClientSession:
    return aiohttp.ClientSession(
        timeout=timeout, connector=aiohttp.TCPConnector(ssl=SSL_CONTEXT)
    )

KEY_ALPHABET = string.ascii_uppercase + string.digits
KEY_BLOCKS = 4
KEY_BLOCK_LEN = 5


def esc(text) -> str:
    return escape(str(text if text is not None else ""), quote=False)


ITEM_SEPARATOR = "\\n"


def split_items(text: str) -> list[str]:
    return [part.strip() for part in text.split(ITEM_SEPARATOR) if part.strip()]


def preview(text: str, limit: int = 110) -> str:
    flat = " ⏎ ".join(line.strip() for line in text.splitlines() if line.strip())
    return flat if len(flat) <= limit else flat[:limit].rstrip() + "…"


def money(value) -> str:
    value = float(value)
    if value.is_integer():
        return f"{int(value)} {CURRENCY}"
    return f"{value:.2f} {CURRENCY}"


def generate_key() -> str:
    blocks = [
        "".join(secrets.choice(KEY_ALPHABET) for _ in range(KEY_BLOCK_LEN))
        for _ in range(KEY_BLOCKS)
    ]
    return "-".join(blocks)


def write_key(key: str) -> None:
    ADM_KEY_FILE.write_text(key + "\n", encoding="utf-8")


def read_key() -> str:
    if not ADM_KEY_FILE.exists():
        key = generate_key()
        write_key(key)
        return key
    key = ADM_KEY_FILE.read_text(encoding="utf-8").strip()
    if not key:
        key = generate_key()
        write_key(key)
    return key


def rotate_key() -> str:
    key = generate_key()
    write_key(key)
    return key


def check_key(candidate: str) -> bool:
    return secrets.compare_digest(
        candidate.strip().upper().encode(), read_key().upper().encode()
    )
