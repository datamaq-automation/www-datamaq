#!/usr/bin/env bash
set -euo pipefail

# Helper para medir tiempo de cada paso
_time_step() {
  local description="$1"
  shift
  echo "▶️  $description"
  local start=$(date +%s)
  "$@"
  local end=$(date +%s)
  echo "✅ $description ($(($end - $start))s)"
}

# Flags
FAST=false
while [[ "$#" -gt 0 ]]; do
  case $1 in
    --fast) FAST=true; shift;;
    *) shift;;
  esac
done

# Selección del ejecutable Python
if [ -f ".venv/bin/python" ]; then
  PYTHON=".venv/bin/python"
else
  PYTHON="python3"
fi
: "${PYTHONPATH:=.}"; export PYTHONPATH

# 1️⃣ CSS crítico (solo en modo full)
if ! $FAST; then
  _time_step "Generar CSS crítico" $PYTHON scripts/build_critical_css.py
  # Sin _time_step: envuelto en `||` el set -e queda suspendido y el guard nunca corta.
  if ! git diff --quiet templates/sitio/partials/critical_css.html; then echo "Error: CSS crítico modificado"; exit 1; fi
fi

# 2️⃣ Compilación Tailwind (solo en modo full)
if ! $FAST; then
  _time_step "Compilar Tailwind CSS" npm run build:css
  if ! git diff --quiet static/css/index.css; then echo "Error: CSS compilado modificado"; exit 1; fi
fi

# 3️⃣ Validar YAML
_time_step "Validar contenidos YAML" $PYTHON scripts/validate_content.py

# 4️⃣ Validar templates Jinja
_time_step "Validar templates" $PYTHON scripts/validate_templates.py

# 5️⃣ Verificar Clean Architecture (solo en modo full)
if ! $FAST; then
  _time_step "Verificar Clean Architecture" $PYTHON scripts/verify_architecture.py
fi

# Selección de binarios de venv con fallback al PATH global
RUFF_BIN="ruff"
[ -f ".venv/bin/ruff" ] && RUFF_BIN=".venv/bin/ruff"
# pyright vía `python -m`, no el script .venv/bin/pyright: su shebang tiene la ruta
# absoluta de cuando se creó el venv, y queda roto ("bad interpreter") si el repo se
# movió de carpeta después — $PYTHON (.venv/bin/python, symlink al intérprete del
# sistema) no tiene ese problema.
PYRIGHT_CMD=("$PYTHON" "-m" "pyright")
if [ ! -f ".venv/bin/python" ] && [ -f "node_modules/.bin/pyright" ]; then
  PYRIGHT_CMD=("node_modules/.bin/pyright")
fi

# 6️⃣ Linter ruff
_time_step "Lint con ruff" $RUFF_BIN check src/ tests/ scripts/
_time_step "Formato con ruff" $RUFF_BIN format --check src/ tests/ scripts/

# 7️⃣ Pyright (tipado estricto)
_time_step "Chequeo de tipado con pyright" "${PYRIGHT_CMD[@]}"

# 8️⃣ Tests unitarios con cobertura (solo en modo full)
if ! $FAST; then
  _time_step "Ejecutar pruebas con cobertura" $PYTHON -m pytest --cov=src --cov-fail-under=85
else
  echo "⚡ Modo fast: se omitieron tests y cobertura"
fi

echo "🎉 Quality gate completado exitosamente"
