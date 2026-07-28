import uuid

import aiohttp

from database import db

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


async def create_transaction(
    amount: float, description: str, payload: str,
    return_url: str, failed_url: str,
) -> dict:
    method = (await db.get_setting("platega_method")).strip() or "0"

    body = {
        "paymentDetails": {"amount": round(float(amount), 2), "currency": "RUB"},
        "description": description[:200] or "Оплата заказа",
        "return": return_url,
        "failedUrl": failed_url,
        "payload": payload,
    }
    if method != "0":
        body["paymentMethod"] = int(method)

    async with aiohttp.ClientSession(timeout=TIMEOUT) as session:
        async with session.post(
            f"{BASE_URL}/transaction/process", json=body, headers=await _headers()
        ) as resp:
            text = await resp.text()
            if resp.status == 401:
                raise PlategaError("Platega отклонила ключи: 401 Unauthorized")
            if resp.status >= 400:
                raise PlategaError(f"Platega вернула {resp.status}: {text[:300]}")
            try:
                data = await resp.json(content_type=None)
            except Exception:
                raise PlategaError(f"Platega вернула не JSON: {text[:300]}")

    if not data.get("redirect"):
        raise PlategaError(f"В ответе Platega нет ссылки на оплату: {str(data)[:300]}")
    return data


async def get_transaction(transaction_id: str) -> dict:
    async with aiohttp.ClientSession(timeout=TIMEOUT) as session:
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
    async with aiohttp.ClientSession(timeout=TIMEOUT) as session:
        async with session.get(
            f"{BASE_URL}/transaction/{probe}", headers=await _headers()
        ) as resp:
            if resp.status == 401:
                return False, "401 Unauthorized — Merchant ID или секретный ключ неверны"
            if resp.status in (200, 404):
                return True, "Ключи приняты, соединение с Platega установлено"
            return False, f"Неожиданный ответ Platega: {resp.status}"
