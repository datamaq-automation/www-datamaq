"""src/domain/leads/services/avisos.py — Cuándo se reintenta un aviso de consulta y qué canales le faltan."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from collections.abc import Collection
from datetime import datetime, timedelta
from typing import cast

ESPERAS_MIN = (1, 2, 5, 15, 30, 60)
"""Minutos hasta el intento siguiente, según los que ya hubo. La última se repite."""
MAX_INTENTOS = 29
"""Con esas esperas, el último sale a las 24 horas."""
INTENTO_DE_ALARMA = 6
"""Sale a los 53 minutos. Si también falla, se avisa por el canal que funciona y se sigue intentando."""
DEMORADO = timedelta(minutes=10)
"""Pasado ese tiempo, el aviso dice cuándo llegó la consulta: si no, parecería recién enviada."""
CANALES_LISTOS = "canales_listos"
"""Clave del aviso guardado: los canales que no hay que repetir. Sin ella van todos."""
EQUIPO_AVISADO = "equipo_avisado"
"""True si ya entregó algún canal de aviso, aunque hoy no esté configurado. La medición no cuenta."""
RECIBIDA_EN = "recibida_en"


def listos(aviso: dict[str, object]) -> list[str]:
    """Sirve para el aviso guardado y para el resultado de un envío."""
    canales = aviso.get(CANALES_LISTOS)
    return cast(list[str], canales) if isinstance(canales, list) else []


def con_avance(aviso: dict[str, object], resultado: dict[str, object]) -> dict[str, object]:
    """El aviso para guardar, con lo que ya entregó cada canal."""
    return {
        **aviso,
        CANALES_LISTOS: listos(resultado),
        EQUIPO_AVISADO: bool(aviso.get(EQUIPO_AVISADO) or resultado.get(EQUIPO_AVISADO)),
    }


def faltantes(resultado: dict[str, object]) -> dict[str, str]:
    """Los canales por los que el equipo todavía no recibió el aviso, y por qué."""
    faltan = resultado.get("faltan")
    return cast(dict[str, str], faltan) if isinstance(faltan, dict) else {}


def motivo_de(faltan: dict[str, str]) -> str:
    return "falta: " + ", ".join(f"{canal} ({motivo})" for canal, motivo in sorted(faltan.items()))


def recibida_si_demorado(aviso: dict[str, object], ahora: datetime) -> datetime | None:
    """Cuándo llegó la consulta, si el aviso sale tarde."""
    guardada = aviso.get(RECIBIDA_EN)
    if not isinstance(guardada, str):
        return None
    recibida = datetime.fromisoformat(guardada)
    return recibida if ahora - recibida > DEMORADO else None


def toca_alarma(intento: int, max_intentos: int) -> bool:
    return intento in {INTENTO_DE_ALARMA, max_intentos}


def texto_de_alarma(lead_id: str, faltan: Collection[str], *, ultimo: bool) -> tuple[str, str]:
    """Asunto y cuerpo, sin datos de la persona."""
    canales = " ni ".join(sorted(faltan))
    sigue = "No se intenta más." if ultimo else "Se sigue intentando durante 24 horas."
    asunto = f"[Avisos] La consulta {lead_id[:8]} no salió por {canales}"
    return asunto, f"El aviso de la consulta {lead_id} no salió por {canales}. Por este canal sí. {sigue}"
