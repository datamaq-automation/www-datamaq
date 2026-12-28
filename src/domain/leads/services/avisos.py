"""src/domain/leads/services/avisos.py — Cuándo se reintenta un aviso de consulta y qué canales le faltan."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from collections.abc import Collection
from typing import cast

ESPERAS_MIN = (1, 2, 5, 15, 30, 60)
"""Minutos hasta el intento siguiente, según los que ya hubo. La última se repite."""
MAX_INTENTOS = 29
"""Con esas esperas, el último sale a las 24 horas."""
INTENTO_DE_ALARMA = 6
"""Sale a los 53 minutos. Si también falla, se avisa por el canal que funciona y se sigue intentando."""
CANALES_PENDIENTES = "canales_pendientes"
"""Clave del aviso guardado. Sin ella, no salió por ninguno: van todos, también los de medición."""


def con_pendientes(aviso: dict[str, object], faltan: Collection[str]) -> dict[str, object]:
    return {**aviso, CANALES_PENDIENTES: sorted(faltan)}


def pendientes(aviso: dict[str, object]) -> list[str] | None:
    """Los canales por los que falta salir; None si todavía no se intentó por ninguno."""
    faltan = aviso.get(CANALES_PENDIENTES)
    return cast(list[str], faltan) if isinstance(faltan, list) else None


def faltantes(resultado: dict[str, object]) -> list[str]:
    """Los canales que no entregaron en un envío."""
    faltan = resultado.get("faltan")
    return cast(list[str], faltan) if isinstance(faltan, list) else []


def toca_alarma(intento: int, max_intentos: int) -> bool:
    return intento in {INTENTO_DE_ALARMA, max_intentos}


def texto_de_alarma(lead_id: str, faltan: Collection[str], *, ultimo: bool) -> tuple[str, str]:
    """Asunto y cuerpo, sin datos de la persona."""
    canales = " ni ".join(sorted(faltan))
    sigue = "No se intenta más." if ultimo else "Se sigue intentando durante 24 horas."
    asunto = f"[Avisos] La consulta {lead_id[:8]} no salió por {canales}"
    return asunto, f"El aviso de la consulta {lead_id} no salió por {canales}. Por este canal sí. {sigue}"
