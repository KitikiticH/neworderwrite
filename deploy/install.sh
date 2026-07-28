#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP_USER="${APP_USER:-ordershop}"
SERVICE_NAME="${SERVICE_NAME:-ordershop}"
PYTHON="${PYTHON:-python3}"

die() { echo "Ошибка: $*" >&2; exit 1; }
info() { echo "==> $*"; }

[[ $EUID -eq 0 ]] || die "запустите через sudo"

info "Проверка Python"
command -v "$PYTHON" >/dev/null || die "$PYTHON не найден"
"$PYTHON" - <<'PY' || die "нужен Python 3.10 или новее"
import sys
sys.exit(0 if sys.version_info >= (3, 10) else 1)
PY
"$PYTHON" -c 'import venv' 2>/dev/null || die "нет модуля venv: apt install python3-venv"

info "Пользователь $APP_USER"
if ! id "$APP_USER" >/dev/null 2>&1; then
    useradd --system --home-dir "$APP_DIR" --shell /usr/sbin/nologin "$APP_USER"
fi

info "Виртуальное окружение"
[[ -d "$APP_DIR/venv" ]] || "$PYTHON" -m venv "$APP_DIR/venv"
"$APP_DIR/venv/bin/pip" install --upgrade pip --quiet
"$APP_DIR/venv/bin/pip" install -r "$APP_DIR/requirements.txt" --quiet

info "Файл .env"
if [[ ! -f "$APP_DIR/.env" ]]; then
    sed -E 's|^TOKEN=.*|TOKEN=|' "$APP_DIR/.env.example" > "$APP_DIR/.env"
    echo "    Создан $APP_DIR/.env"
fi

NEEDS_SETUP=0
grep -qE '^TOKEN=.+' "$APP_DIR/.env" || NEEDS_SETUP=1

info "Права доступа"
chown -R "$APP_USER:$APP_USER" "$APP_DIR"
chmod 600 "$APP_DIR/.env"
[[ -f "$APP_DIR/adm-key.txt" ]] && chmod 600 "$APP_DIR/adm-key.txt"

info "Служба systemd"
sed -e "s|/opt/ordershop|$APP_DIR|g" \
    -e "s|^User=.*|User=$APP_USER|" \
    -e "s|^Group=.*|Group=$APP_USER|" \
    "$APP_DIR/deploy/ordershop.service" > "/etc/systemd/system/$SERVICE_NAME.service"

systemctl daemon-reload
systemctl enable "$SERVICE_NAME" >/dev/null

echo
echo "Установка завершена."

if [[ $NEEDS_SETUP -eq 1 ]]; then
    echo
    echo "  Токен бота ещё не задан. Запустите мастер настройки:"
    echo
    echo "      sudo -u $APP_USER $APP_DIR/venv/bin/python $APP_DIR/main.py"
    echo
    echo "  Он спросит токен, проверит его в Telegram и запишет в .env."
    echo "  После этого остановите мастер (Ctrl+C) и запустите службу."
    echo
fi

echo "  Запуск:  systemctl start $SERVICE_NAME"
echo "  Статус:  systemctl status $SERVICE_NAME"
echo "  Логи:    journalctl -u $SERVICE_NAME -f"
echo "  Ключ:    cat $APP_DIR/adm-key.txt"
