"""tests/integration/test_registro_en_salida.py — Lo que registran los módulos de `src` llega a la salida del servicio.

`caplog` no alcanza: captura aunque el logger no tenga salida. Por eso se mira lo que escribe un proceso aparte.
"""

import subprocess
import sys

from src.application.chat.use_cases.medir_contencion import medir_contencion

PROGRAMA = """
import logging
import src.infrastructure.fastapi.app
from src.application.chat.use_cases import atender_mensaje
atender_mensaje.logger.info("[Chat] Vuelta: conversacion=%s derivada=%s faqs=%s", 7, "no", "horario")
logging.getLogger("app").info("linea de app")
"""


def test_la_vuelta_del_chat_sale_una_vez_y_se_puede_medir() -> None:
    proceso = subprocess.run([sys.executable, "-c", PROGRAMA], capture_output=True, text=True, timeout=60, check=True)
    lineas = (proceso.stdout + proceso.stderr).splitlines()
    assert sum("[Chat] Vuelta" in linea for linea in lineas) == 1
    assert sum("linea de app" in linea for linea in lineas) == 1
    contencion = medir_contencion(lineas)
    assert (contencion.total, contencion.resueltas, contencion.preguntas) == (1, 1, {"horario": 1})
