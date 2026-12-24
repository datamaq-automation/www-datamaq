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
uso() {
  cat <<'AYUDA'
Uso: ./scripts/quality_gate.sh [--fast | --tests-rapidos | --sin-tests | --grupo NOMBRE | --cobertura]
  (sin opción)      Todo: CSS, contenido, arquitectura, lint, tipos, tests, navegador y cobertura.
  --tests-rapidos   Controles estáticos y tests sin HTTP ni navegador. Para usar mientras se programa.
  --fast            Solo controles estáticos, sin tests. Lo usa el hook pre-push.
Partes en que el CI reparte lo mismo que corre sin opción:
  --sin-tests       Todos los controles que no son tests.
  --grupo NOMBRE    Los tests de un grupo (ver GRUPOS), con su cobertura en tmp/partes/.
  --cobertura       Junta la cobertura de todos los grupos y exige el mínimo.
AYUDA
}
FAST=false
TESTS_RAPIDOS=false
SIN_TESTS=false
GRUPO=""
COBERTURA=false
while [[ "$#" -gt 0 ]]; do
  case $1 in
    --fast) FAST=true; shift;;
    --tests-rapidos) FAST=true; TESTS_RAPIDOS=true; shift;;
    --sin-tests) SIN_TESTS=true; shift;;
    --grupo) GRUPO="${2:-}"; [ -n "$GRUPO" ] || { echo "Error: --grupo necesita un nombre" >&2; uso >&2; exit 2; }; shift 2;;
    --cobertura) COBERTURA=true; shift;;
    -h|--help) uso; exit 0;;
    # Una opción mal escrita corta: ignorarla haría creer que corrió otra cosa.
    *) echo "Error: opción desconocida: $1" >&2; uso >&2; exit 2;;
  esac
done

# Selección del ejecutable Python
if [ -f ".venv/bin/python" ]; then
  PYTHON=".venv/bin/python"
elif [ -f "venv/bin/python" ]; then
  PYTHON="venv/bin/python"
else
  PYTHON="python3"
fi
: "${PYTHONPATH:=.}"; export PYTHONPATH

PARTES="tmp/partes"
GRUPOS=(navegador-chat navegador-paginas e2e-variantes e2e resto)
NAVEGADOR_CHAT=(tests/e2e/navegador/test_flotantes.py tests/e2e/navegador/test_chat_propio.py)
# Generan el sitio de nuevo con otra configuración: son los más lentos sin navegador.
E2E_VARIANTES=(
  tests/e2e/test_chatwoot_widget.py
  tests/e2e/test_staging_noindex.py
  tests/e2e/test_es_whatsapp.py
  tests/e2e/test_asistente_interruptor.py
  tests/e2e/test_chatbot_calificacion.py
)

# Cada test cae en un solo grupo. «navegador-paginas», «e2e» y «resto» se definen por exclusión: un archivo nuevo entra solo.
if [ -n "$GRUPO" ]; then
  case "$GRUPO" in
    navegador-chat) RUTAS=("${NAVEGADOR_CHAT[@]}");;
    navegador-paginas) RUTAS=(tests/e2e/navegador "${NAVEGADOR_CHAT[@]/#/--ignore=}");;
    e2e-variantes) RUTAS=("${E2E_VARIANTES[@]}");;
    e2e) RUTAS=(tests/e2e --ignore=tests/e2e/navegador "${E2E_VARIANTES[@]/#/--ignore=}");;
    resto) RUTAS=(tests --ignore=tests/e2e);;
    *) echo "Error: grupo desconocido: $GRUPO (${GRUPOS[*]})" >&2; exit 2;;
  esac
  mkdir -p "$PARTES"
  # Hay tests que se arman con el sitemap de public/: sin el sitio generado no existirían.
  _time_step "Generar sitio estático en public/" "$PYTHON" -m src.infrastructure.cli.generar_sitio
  # Una parte sola no llega al mínimo de cobertura: se exige sobre todas juntas, con --cobertura.
  COVERAGE_FILE="$PARTES/cobertura-$GRUPO" _time_step "Tests del grupo $GRUPO" \
    "$PYTHON" -m pytest "${RUTAS[@]}" -n "${PYTEST_WORKERS:-4}" --cov=src --cov-fail-under=0 --cov-report= \
    --junitxml="$PARTES/tests-$GRUPO.xml" --durations=25
  exit 0
fi

if $COBERTURA; then
  for grupo in "${GRUPOS[@]}"; do
    [ -s "$PARTES/cobertura-$grupo" ] || { echo "Error: falta la cobertura del grupo $grupo" >&2; exit 1; }
  done
  "$PYTHON" -m coverage combine --keep "${GRUPOS[@]/#/$PARTES/cobertura-}"
  "$PYTHON" -m coverage report --fail-under=85
  exit 0
fi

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
[ -f "venv/bin/ruff" ] && RUFF_BIN="venv/bin/ruff"
PYRIGHT_CMD=("$PYTHON" "-m" "pyright")
if [ ! -f ".venv/bin/python" ] && [ ! -f "venv/bin/python" ] && [ -f "node_modules/.bin/pyright" ]; then
  PYRIGHT_CMD=("node_modules/.bin/pyright")
fi

# 6️⃣ Linter ruff
_time_step "Lint con ruff" $RUFF_BIN check src/ tests/ scripts/
_time_step "Formato con ruff" $RUFF_BIN format --check src/ tests/ scripts/

# 7️⃣ Pyright (tipado estricto)
_time_step "Chequeo de tipado con pyright" "${PYRIGHT_CMD[@]}"

# 7️⃣b Tipos de JavaScript (JSDoc con TypeScript)
_time_step "Chequeo de tipado de JavaScript" npm run --silent typecheck:js

# 8️⃣ Tests con cobertura (solo en modo full). En paralelo: PYTEST_WORKERS=1 para depurar en serie.
if $SIN_TESTS; then
  _time_step "Generar sitio estático en public/" $PYTHON -m src.infrastructure.cli.generar_sitio
elif ! $FAST; then
  _time_step "Generar sitio estático en public/" $PYTHON -m src.infrastructure.cli.generar_sitio
  _time_step "Ejecutar pruebas con cobertura" $PYTHON -m pytest -n "${PYTEST_WORKERS:-4}" --cov=src --cov-fail-under=85
elif $TESTS_RAPIDOS; then
  _time_step "Ejecutar tests rápidos" $PYTHON -m pytest -q -n "${PYTEST_WORKERS:-4}" tests --ignore=tests/e2e
else
  echo "⚡ Modo fast: se omitieron tests y cobertura"
fi

echo "🎉 Quality gate completado exitosamente"
