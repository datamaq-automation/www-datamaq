#!/usr/bin/env bash
set -euo pipefail

# Orquesta la generación del sitio estático en public/.
if [ -x "venv/bin/python3" ]; then
  PYTHON="venv/bin/python3"
elif [ -x ".venv/bin/python3" ]; then
  PYTHON=".venv/bin/python3"
else
  PYTHON="python3"
fi

PYTHONPATH=. "$PYTHON" -m src.infrastructure.cli.generar_sitio
