# SPDX-License-Identifier: AGPL-3.0-or-later
"""scripts/probar_arranque.py — Arranca el sitio desde cero, con base y public/ temporales, y guarda una consulta.

Uso: python scripts/probar_arranque.py [SEGUNDOS]   Tiempo encendido antes de revisar el log (default: 10).
"""

from __future__ import annotations

import json
import os
import re
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ERRORES = re.compile(r"Traceback|OperationalError|no such table|greenlet")
CONSULTA = {"name": "Prueba de arranque", "email": "prueba@example.com", "comment": "Consulta de prueba"}


def _entorno(temporal: Path) -> dict[str, str]:
    """El entorno pesa más que .env: nada sale por el correo ni el Telegram de quien lo corre."""
    vacias = ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "SMTP_USERNAME", "SMTP_PASSWORD", "GA4_API_SECRET")
    return {
        **os.environ,
        **dict.fromkeys((*vacias, "TURNSTILE_SECRET_KEY"), ""),
        "ENVIRONMENT": "test",
        "CHATWOOT_ENABLED": "false",
        "OUTBOX_WORKER_ENABLED": "true",
        "PYTHONPATH": str(RAIZ),
        "PUBLIC_DIR": str(temporal / "public"),
        "DATABASE_URL": f"sqlite+aiosqlite:///{temporal / 'leads.db'}",
    }


def _pedir(url: str, cuerpo: dict[str, str] | None = None) -> int:
    """Código HTTP, o 0 si el servidor todavía no responde."""
    datos = None if cuerpo is None else json.dumps(cuerpo).encode()
    pedido = urllib.request.Request(url, data=datos, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(pedido, timeout=10) as respuesta:
            return int(respuesta.status)
    except urllib.error.HTTPError as exc:
        return exc.code
    except OSError:
        return 0


def _probar(base: str, temporal: Path, segundos: int) -> str | None:
    """Recorre lo mínimo que tiene que andar. Devuelve el problema, o None."""
    limite = time.monotonic() + 30
    while _pedir(base + "/") != 200:
        if time.monotonic() > limite:
            return "la home no responde"
        time.sleep(0.5)
    codigo = _pedir(base + "/api/v1/contact", CONSULTA)
    if codigo not in (200, 201):
        return f"guardar una consulta respondió {codigo}"
    with sqlite3.connect(temporal / "leads.db") as conexion:
        filas = conexion.execute("SELECT count(*) FROM leads").fetchone()[0]
    if filas != 1:
        return f"la consulta no quedó en la base ({filas} filas)"
    time.sleep(segundos)
    return None


def main() -> int:
    """Prepara, arranca, prueba y apaga."""
    segundos = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    with tempfile.TemporaryDirectory() as carpeta:
        temporal = Path(carpeta)
        entorno = _entorno(temporal)
        for modulo in ("preparar_base_local", "generar_sitio"):
            orden = [sys.executable, "-m", f"src.infrastructure.cli.{modulo}"]
            subprocess.run(orden, cwd=RAIZ, env=entorno, check=True)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            puerto = str(s.getsockname()[1])
        registro = temporal / "servidor.log"
        with registro.open("w", encoding="utf-8") as salida:
            orden = [sys.executable, "-m", "uvicorn", "src.infrastructure.fastapi.app:app", "--port", puerto]
            servidor = subprocess.Popen(orden, cwd=RAIZ, env=entorno, stdout=salida, stderr=subprocess.STDOUT)
            try:
                problema = _probar(f"http://127.0.0.1:{puerto}", temporal, segundos)
            finally:
                servidor.terminate()
                servidor.wait(timeout=15)
        texto = registro.read_text(encoding="utf-8")
    if problema is None and ERRORES.search(texto):
        problema = "el servidor registró errores de base"
    if problema:
        print(f"Error: {problema}\n{texto[-4000:]}", file=sys.stderr)
        return 1
    print(f"Arranque correcto: home, consulta guardada y {segundos} s sin errores de base.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
