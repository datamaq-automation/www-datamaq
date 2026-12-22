"""src/domain/leads/services/retencion.py — Plazos de conservación de las consultas (decisión 2026-12-20)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import calendar
from dataclasses import dataclass
from datetime import UTC, datetime

NO_CONVERTIDAS_MESES = 24
CONVERTIDAS_MESES = 120  # 10 años, CCyC art. 328


@dataclass(frozen=True)
class PlazosConservacion:
    """Meses que se conserva una consulta desde su último contacto, según haya pasado a trabajo o no."""

    no_convertidas_meses: int = NO_CONVERTIDAS_MESES
    convertidas_meses: int = CONVERTIDAS_MESES


@dataclass(frozen=True)
class RegistroRetencion:
    """Fechas de un lead que alcanzan para decidir si su plazo venció. Sin datos personales."""

    id: str
    created_at: datetime
    contacted_at: datetime | None = None
    quoted_at: datetime | None = None
    closed_at: datetime | None = None
    converted_at: datetime | None = None

    @property
    def convertida(self) -> bool:
        return self.converted_at is not None

    @property
    def ultimo_contacto(self) -> datetime:
        """La fecha más reciente entre el alta, el contacto, el presupuesto, el cierre y la conversión."""
        fechas = (self.created_at, self.contacted_at, self.quoted_at, self.closed_at, self.converted_at)
        return max((f for f in fechas if f is not None), key=_como_utc_aware)


def _como_utc_aware(fecha: datetime) -> datetime:
    """Normaliza fechas naive (leídas de BD) o con tz a UTC aware para comparar sin TypeError."""
    if fecha.tzinfo is None:
        return fecha.replace(tzinfo=UTC)
    return fecha.astimezone(UTC)


def sumar_meses(fecha: datetime, meses: int) -> datetime:
    """Suma meses calendario; si el día no existe en el mes de destino, usa el último (31 ene + 1 mes = 28 feb)."""
    indice = fecha.year * 12 + (fecha.month - 1) + meses
    anio, mes = divmod(indice, 12)
    dia = min(fecha.day, calendar.monthrange(anio, mes + 1)[1])
    return fecha.replace(year=anio, month=mes + 1, day=dia)


def vencio(registro: RegistroRetencion, ahora: datetime, plazos: PlazosConservacion) -> bool:
    """True si pasó MÁS del plazo desde el último contacto (justo en el plazo todavía se conserva)."""
    meses = plazos.convertidas_meses if registro.convertida else plazos.no_convertidas_meses
    return _como_utc_aware(sumar_meses(registro.ultimo_contacto, meses)) < _como_utc_aware(ahora)
