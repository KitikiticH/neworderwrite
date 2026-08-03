import json
import uuid

import aiohttp

from database import db
from logger import log
from utils import http_session

BASE_URL = "https://app.platega.io"
TIMEOUT = aiohttp.ClientTimeout(total=30)

METHODS = {
    "0": "Универсальная форма (выбирает покупатель)",
    "2": "СБП QR + SberPay",
    "11": "Карточный эквайринг",
    "12": "Международный эквайринг",
    "13": "Криптовалюта",
}

STATUS_PENDING = "PENDING"
STATUS_CONFIRMED = "CONFIRMED"
STATUS_CANCELED = "CANCELED"
STATUS_CHARGEBACKED = "CHARGEBACKED"


class PlategaError(Exception):
    pass


async def credentials() -> tuple[str, str]:
    merchant = (await db.get_setting("platega_merchant")).strip()
    secret = (await db.get_setting("platega_secret")).strip()
    return merchant, secret


async def is_enabled() -> bool:
    merchant, secret = await credentials()
    return bool(merchant and secret) and await db.get_setting("platega_enabled") == "1"


async def _headers() -> dict:
    merchant, secret = await credentials()
    if not merchant or not secret:
        raise PlategaError("Не заданы Merchant ID и секретный ключ Platega")
    return {
        "X-MerchantId": merchant,
        "X-Secret": secret,
        "Content-Type": "application/json",
    }


def amount_value(amount: float) -> float | int:
    value = round(float(amount), 2)
    return int(value) if float(value).is_integer() else value


async def build_body(
    amount: float, description: str, payload: str,
    return_url: str, failed_url: str, method: str = "",
    user_id: str = "", username: str = "",
) -> dict:
    if not method:
        method = (await db.platega_methods())[0]

    body = {}
    if method != "0":
        body["paymentMethod"] = int(method)

    body.update({
        "paymentDetails": {"amount": amount_value(amount), "currency": "RUB"},
        "description": description[:200] or "Оплата заказа",
        "return": return_url,
        "failedUrl": failed_url,
        "payload": payload,
        "metadata": {
            "userId": str(user_id or ""),
            "userName": f"@{username}" if username else "",
        },
    })
    return body


def payment_link(data: dict) -> str:
    for key in ("redirect", "url", "paymentUrl", "link"):
        value = data.get(key)
        if isinstance(value, str) and value.startswith("http"):
            return value
    return ""


def endpoint_for(body: dict) -> str:
    return "/transaction/process" if "paymentMethod" in body else "/v2/transaction/process"


async def send_transaction(body: dict) -> tuple[int, str]:
    path = endpoint_for(body)
    async with http_session(TIMEOUT) as session:
        async with session.post(
            f"{BASE_URL}{path}", json=body, headers=await _headers()
        ) as resp:
            status, text = resp.status, await resp.text()

    sent = body.get("paymentMethod", "не передан")
    log.info(f"Platega POST {path} paymentMethod={sent} → HTTP {status}")
    log.info(f"Platega ответ: {text[:1000]}")
    return status, text


async def create_transaction(
    amount: float, description: str, payload: str,
    return_url: str, failed_url: str, method: str = "",
    user_id: str = "", username: str = "",
) -> dict:
    body = await build_body(
        amount, description, payload, return_url, failed_url, method, user_id, username
    )
    status, text = await send_transaction(body)

    if status == 401:
        raise PlategaError(f"401 Unauthorized — ключи отклонены. Ответ: {text[:300]}")
    if status >= 400:
        raise PlategaError(f"HTTP {status}. Ответ: {text[:300]}")

    try:
        data = json.loads(text)
    except ValueError:
        raise PlategaError(f"HTTP {status}, но ответ не JSON: {text[:300]}")

    if not payment_link(data):
        raise PlategaError(f"HTTP {status}, но в ответе нет ссылки на оплату: {text[:300]}")
    return data


async def get_transaction(transaction_id: str) -> dict:
    async with http_session(TIMEOUT) as session:
        async with session.get(
            f"{BASE_URL}/transaction/{transaction_id}", headers=await _headers()
        ) as resp:
            text = await resp.text()
            if resp.status == 404:
                raise PlategaError("Транзакция не найдена")
            if resp.status >= 400:
                raise PlategaError(f"Platega вернула {resp.status}: {text[:300]}")
            try:
                return await resp.json(content_type=None)
            except Exception:
                raise PlategaError(f"Platega вернула не JSON: {text[:300]}")


async def check_credentials() -> tuple[bool, str]:
    probe = str(uuid.uuid4())
    async with http_session(TIMEOUT) as session:
        async with session.get(
            f"{BASE_URL}/transaction/{probe}", headers=await _headers()
        ) as resp:
            if resp.status == 401:
                return False, "401 Unauthorized — Merchant ID или секретный ключ неверны"
            if resp.status in (200, 404):
                return True, "Ключи приняты, соединение с Platega установлено"
            return False, f"Неожиданный ответ Platega: {resp.status}"
