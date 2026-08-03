import ipaddress

import aiohttp

from config import CALLBACK_URL, TUNNEL_FILE, WEBHOOK_PATH
from database import db
from utils import http_session

IP_SERVICES = (
    "https://api.ipify.org",
    "https://ifconfig.me/ip",
    "https://icanhazip.com",
    "https://ipinfo.io/ip",
)
TIMEOUT = aiohttp.ClientTimeout(total=8)


def is_public(value: str) -> bool:
    try:
        addr = ipaddress.ip_address(value.strip())
    except ValueError:
        return False
    return addr.is_global


def looks_like_ip(value: str) -> bool:
    try:
        ipaddress.ip_address(value.strip().strip("[]"))
    except ValueError:
        return False
    return True


async def detect_public_ip() -> str:
    async with http_session(TIMEOUT) as session:
        for url in IP_SERVICES:
            try:
                async with session.get(url) as resp:
                    if resp.status != 200:
                        continue
                    value = (await resp.text()).strip()
            except Exception:
                continue
            if is_public(value):
                return value
    return ""


def compose(host: str) -> str:
    host = host.strip().rstrip("/")
    if not host:
        return ""

    if host.startswith("http://"):
        host = "https://" + host[len("http://"):]

    if not host.startswith("https://"):
        if looks_like_ip(host):
            addr = ipaddress.ip_address(host.strip("[]"))
            host = f"[{host}]" if addr.version == 6 else host
        host = f"https://{host}"

    if host.endswith(WEBHOOK_PATH):
        return host
    return f"{host}{WEBHOOK_PATH}"


async def probe(url: str) -> tuple[bool, str]:
    health = url.rsplit(WEBHOOK_PATH, 1)[0] + "/health"
    try:
        async with http_session(TIMEOUT) as session:
            async with session.get(health) as resp:
                if resp.status == 200:
                    return True, f"Адрес доступен снаружи, {health} ответил 200 OK"
                return False, f"{health} ответил {resp.status}, ожидался 200"
    except aiohttp.ClientConnectorCertificateError as exc:
        return False, f"Сертификат не принят: {exc}. Platega такой адрес отвергнет."
    except aiohttp.ClientConnectorError as exc:
        return False, f"Не удалось подключиться: {exc}"
    except Exception as exc:
        return False, f"Проверка не удалась: {exc}"


def read_tunnel_url() -> str:
    try:
        return TUNNEL_FILE.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


async def callback_url() -> str:
    saved = (await db.get_setting("platega_callback")).strip()
    return saved or CALLBACK_URL


async def callback_source() -> str:
    if (await db.get_setting("platega_callback")).strip():
        return "задан в админ-панели"
    if CALLBACK_URL:
        return "взят из WEBHOOK_HOST в .env"
    return "не задан"


async def resolve_callback_url() -> tuple[str, str]:
    tunnel = read_tunnel_url()
    if tunnel:
        url = compose(tunnel)
        if url != (await db.get_setting("platega_callback")).strip():
            await db.set_setting("platega_callback", url)
        return url, "туннель Cloudflare"

    saved = (await db.get_setting("platega_callback")).strip()
    if saved:
        return saved, "задан в админ-панели"

    if CALLBACK_URL:
        return CALLBACK_URL, "WEBHOOK_HOST из .env"

    ip = await detect_public_ip()
    if ip:
        url = compose(ip)
        await db.set_setting("platega_callback", url)
        return url, "определён по внешнему IP"

    return "", "не определён"
