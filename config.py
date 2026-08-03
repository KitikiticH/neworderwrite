import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent

load_dotenv(BASE_DIR / ".env")

TOKEN = os.getenv("TOKEN", "").strip().strip("'\"")

ADMINS = {
    int(x) for x in os.getenv("ADMINS", "").replace(" ", "").split(",") if x.isdigit()
}

DB_PATH = BASE_DIR / "database" / "shop.db"
ADM_KEY_FILE = BASE_DIR / "adm-key.txt"
LOG_FILE = Path(os.getenv("LOG_FILE") or BASE_DIR / "logger" / "log.txt")

CURRENCY = "₽"

WEBHOOK_HOST = os.getenv("WEBHOOK_HOST", "").strip().strip("'\"").rstrip("/")
WEBHOOK_PATH = os.getenv("WEBHOOK_PATH", "/platega/callback").strip().strip("'\"")
WEBHOOK_BIND = os.getenv("WEBHOOK_BIND", "127.0.0.1").strip().strip("'\"")
WEBHOOK_PORT = int(os.getenv("WEBHOOK_PORT", "8080"))

CALLBACK_URL = f"{WEBHOOK_HOST}{WEBHOOK_PATH}" if WEBHOOK_HOST else ""
TUNNEL_FILE = BASE_DIR / "tunnel-url.txt"

DEFAULT_SETTINGS = {
    "support": "Контакты тех. поддержки пока не указаны администратором.",
    "rules": "Правила пользования ботом пока не заполнены администратором.",
    "pay_card": "",
    "pay_sbp": "",
    "pay_crypto": "",
    "platega_merchant": "",
    "platega_secret": "",
    "platega_method": "0",
    "platega_methods": "",
    "platega_enabled": "0",
    "platega_callback": "",
}
