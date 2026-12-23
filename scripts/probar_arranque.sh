#!/usr/bin/env bash
# probar_arranque.sh — Arranca el sitio desde cero, con base y public/ temporales, y guarda una consulta de prueba.
# Uso: ./scripts/probar_arranque.sh [SEGUNDOS]   Tiempo encendido antes de revisar el log (default: 10).
set -euo pipefail
cd "$(dirname "$0")/.."

SEGUNDOS="${1:-10}"
PYTHON="python3"
[ -x venv/bin/python ] && PYTHON="venv/bin/python"
TEMPORAL="$(mktemp -d)"
LOG="$TEMPORAL/servidor.log"
SERVIDOR=""
limpiar() {
  [ -n "$SERVIDOR" ] && kill "$SERVIDOR" 2>/dev/null || true
  rm -rf "$TEMPORAL"
}
trap limpiar EXIT

# Las variables del entorno pesan más que .env: nada sale por el correo ni el Telegram de quien lo corre.
export PYTHONPATH="$PWD" PUBLIC_DIR="$TEMPORAL/public" DATABASE_URL="sqlite+aiosqlite:///$TEMPORAL/leads.db"
export OUTBOX_WORKER_ENABLED=true TELEGRAM_BOT_TOKEN="" TELEGRAM_CHAT_ID="" SMTP_USERNAME="" SMTP_PASSWORD=""
export CHATWOOT_ENABLED=false TURNSTILE_SECRET_KEY="" GA4_API_SECRET=""

"$PYTHON" -m src.infrastructure.cli.preparar_base_local
"$PYTHON" -m src.infrastructure.cli.generar_sitio
PUERTO="$("$PYTHON" -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')"
"$PYTHON" -m uvicorn src.infrastructure.fastapi.app:app --port "$PUERTO" >"$LOG" 2>&1 &
SERVIDOR=$!

fallar() {
  echo "Error: $1" >&2
  tail -40 "$LOG" >&2
  exit 1
}
for _ in $(seq 60); do
  curl -fs -o /dev/null "http://127.0.0.1:$PUERTO/" && break
  sleep 0.5
done
curl -fs -o /dev/null "http://127.0.0.1:$PUERTO/" || fallar "la home no responde"

CODIGO="$(curl -s -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' \
  -d '{"name": "Prueba de arranque", "email": "prueba@example.com", "comment": "Consulta de prueba"}' \
  "http://127.0.0.1:$PUERTO/api/v1/contact")"
[[ "$CODIGO" == 2* ]] || fallar "guardar una consulta respondió $CODIGO"
GUARDADAS="$("$PYTHON" -c 'import sqlite3, sys; print(sqlite3.connect(sys.argv[1]).execute("SELECT count(*) FROM leads").fetchone()[0])' "$TEMPORAL/leads.db")"
[ "$GUARDADAS" = 1 ] || fallar "la consulta no quedó en la base ($GUARDADAS filas)"

sleep "$SEGUNDOS"
if grep -nE 'Traceback|OperationalError|no such table|greenlet' "$LOG" >&2; then
  fallar "el servidor registró errores"
fi
echo "Arranque correcto: home, consulta guardada y $SEGUNDOS s sin errores de base."
