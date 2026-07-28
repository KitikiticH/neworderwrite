#!/usr/bin/env bash
set -uo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="$APP_DIR/.env"
WRITE=0
[[ "${1:-}" == "--write" ]] && WRITE=1

info() { echo "==> $*"; }
warn() { echo "  ! $*" >&2; }

read_env() {
    local key="$1" default="${2:-}"
    local value
    value=$(grep -E "^${key}=" "$ENV_FILE" 2>/dev/null | tail -1 | cut -d= -f2- | tr -d "'\"" | tr -d '\r')
    echo "${value:-$default}"
}

WEBHOOK_PATH=$(read_env WEBHOOK_PATH "/platega/callback")
WEBHOOK_PORT=$(read_env WEBHOOK_PORT "8080")
CURRENT_HOST=$(read_env WEBHOOK_HOST "")

info "Определяем внешний IP сервера"
IP=""
for service in https://api.ipify.org https://ifconfig.me/ip https://icanhazip.com https://ipinfo.io/ip; do
    IP=$(curl -fsS --max-time 8 "$service" 2>/dev/null | tr -d '[:space:]')
    [[ -n "$IP" ]] && { echo "    $service → $IP"; break; }
done

if [[ -z "$IP" ]]; then
    warn "не удалось определить внешний IP — нет сети или все сервисы недоступны"
    exit 1
fi

if [[ "$IP" =~ ^(10\.|127\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[01])\.) ]]; then
    warn "получен приватный адрес $IP — Platega такие не принимает"
    warn "сервер за NAT: нужен публичный IP или домен"
    exit 1
fi

if [[ "$IP" == *:* ]]; then
    HOST="[$IP]"
else
    HOST="$IP"
fi

URL="https://${HOST}${WEBHOOK_PATH}"

echo
echo "  Внешний IP сервера : $IP"
echo "  Callback URL       : $URL"
echo

if [[ -n "$CURRENT_HOST" ]]; then
    echo "  В .env уже задан WEBHOOK_HOST=$CURRENT_HOST"
    echo "  Домен надёжнее адреса по IP — сертификат на домен живёт 90 дней,"
    echo "  на IP всего 6. Если домен есть, оставьте как есть."
    echo
fi

info "Проверяем, слушает ли бот порт $WEBHOOK_PORT"
if curl -fsS --max-time 5 "http://127.0.0.1:${WEBHOOK_PORT}/health" >/dev/null 2>&1; then
    echo "    локально отвечает"
else
    warn "локально не отвечает — бот не запущен? systemctl status ordershop"
fi

info "Проверяем доступность снаружи"
CODE=$(curl -s -o /dev/null -w "%{http_code}" --max-time 10 "https://${HOST}/health" 2>/dev/null)
if [[ "$CODE" == "200" ]]; then
    echo "    https://${HOST}/health → 200 OK, адрес готов к работе"
else
    warn "https://${HOST}/health вернул '${CODE:-нет ответа}'"
    warn "нужен nginx с сертификатом на этот IP, см. DEPLOY.md, раздел 7.1"
fi

if [[ $WRITE -eq 1 ]]; then
    echo
    info "Записываем WEBHOOK_HOST в .env"
    if [[ ! -f "$ENV_FILE" ]]; then
        warn ".env не найден: $ENV_FILE"
        exit 1
    fi
    cp "$ENV_FILE" "$ENV_FILE.bak"
    if grep -qE '^WEBHOOK_HOST=' "$ENV_FILE"; then
        sed -i "s|^WEBHOOK_HOST=.*|WEBHOOK_HOST=https://${HOST}|" "$ENV_FILE"
    else
        printf '\nWEBHOOK_HOST=https://%s\n' "$HOST" >> "$ENV_FILE"
    fi
    echo "    WEBHOOK_HOST=https://${HOST}"
    echo "    резервная копия: $ENV_FILE.bak"
    echo "    перезапустите бота: sudo systemctl restart ordershop"
else
    echo
    echo "  Записать адрес в .env:  sudo $0 --write"
fi

echo
echo "  Дальше: вставьте Callback URL в ЛК Platega → «Настройки проекта»."
echo "  Бот должен быть запущен — Platega проверит адрес пустым POST-запросом."
