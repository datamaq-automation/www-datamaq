#!/usr/bin/env bash
# run.sh — Servidor de desarrollo local. Los pasos previos están en README.md.
set -euo pipefail

# 8001 por defecto, para convivir con datamaq-telemetry en 8000.
PORT="${PORT:-8001}"
APP="src.infrastructure.fastapi.app:app"
VENV_DIR="venv"

for arg in "$@"; do
  if [ "$arg" = "--debug" ]; then
    export DEBUG=true
    echo "Modo DEBUG activado (DEBUG=true)"
  elif [[ "$arg" =~ ^[0-9]+$ ]]; then
    PORT="$arg"
  else
    echo "Uso: ./run.sh [--debug] [PUERTO]" >&2
    echo "  --debug   Fuerza DEBUG=true (telemetría local :8000, sin caché estática)" >&2
    echo "  PUERTO    Puerto del servidor (default: 8001 o \$PORT)" >&2
    exit 1
  fi
done

# Puerto ocupado: se reemplaza solo un servidor anterior de este mismo sitio. Cualquier otro programa se respeta.
PIDS="$(lsof -t -sTCP:LISTEN -iTCP:"$PORT" 2>/dev/null || true)"
for pid in $PIDS; do
  comando="$(ps -ww -o args= -p "$pid" || true)"
  # Con --reload escucha también un hijo cuyo comando no nombra la aplicación: se mira a su padre.
  padre="$(ps -o ppid= -p "$pid" | tr -d ' ' || true)"
  if [[ "$comando $(ps -ww -o args= -p "${padre:-0}" 2>/dev/null || true)" != *"$APP"* ]]; then
    echo "El puerto $PORT lo usa otro programa (pid $pid): $comando" >&2
    echo "No lo detengo. Elegí otro puerto: ./run.sh 8002" >&2
    exit 1
  fi
  echo "Detengo el servidor anterior de este sitio (pid $pid)"
  kill "$pid" 2>/dev/null || true
done
for _ in 1 2 3 4 5 6 7 8 9 10; do
  [ -z "$PIDS" ] && break
  lsof -t -sTCP:LISTEN -iTCP:"$PORT" >/dev/null 2>&1 || break
  sleep 0.5
done

if [ ! -f .env ]; then
  echo "Falta .env. Crealo con: cp .env.example .env" >&2
  exit 1
fi

if [ ! -d "$VENV_DIR" ]; then
  if [[ ! "$(python3 --version)" =~ ^Python\ 3\.1[2-9] ]]; then
    echo "Hace falta Python 3.12 o superior; python3 es $(python3 --version)." >&2
    exit 1
  fi
  echo "Creando el entorno virtual en $VENV_DIR/..."
  python3 -m venv "$VENV_DIR"
fi
# shellcheck disable=SC1091
source "$VENV_DIR/bin/activate"
if ! python -m pip show -q uvicorn greenlet >/dev/null 2>&1; then
  echo "Instalando dependencias desde requirements.txt..."
  pip install -r requirements.txt
fi

export PYTHONPATH="${PYTHONPATH:+$PYTHONPATH:}$PWD"
# Con otra base (por ejemplo MySQL) o una SQLite vieja, avisa y sigue sin tocarla.
python -m src.infrastructure.cli.preparar_base_local || echo "Sigo sin preparar la base (motivo arriba)." >&2
python -m src.infrastructure.cli.generar_sitio
exec python -m uvicorn "$APP" --reload --reload-dir src --reload-dir data --port "$PORT"
