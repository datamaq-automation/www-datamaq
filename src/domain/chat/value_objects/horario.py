"""src/domain/chat/value_objects/horario.py — Horario de atención y texto de cuándo se responde."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

_DIAS = ("lun", "mar", "mie", "jue", "vie", "sab", "dom")
_NOMBRES = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
_PATRON = re.compile(r"^(\w{3})(?:-(\w{3}))?\s+(\d{1,2}):(\d{2})-(\d{1,2}):(\d{2})\s+(\S+)$")
A_LA_BREVEDAD = "a la brevedad"


@dataclass(frozen=True)
class HorarioAtencion:
    """Días hábiles (0 = lunes) y franja diaria en una zona horaria. Sin feriados."""

    dias: frozenset[int]
    desde: time
    hasta: time
    zona: ZoneInfo

    def _local(self, ahora: datetime) -> datetime:
        return ahora.astimezone(self.zona)

    def en_atencion(self, ahora: datetime) -> bool:
        local = self._local(ahora)
        return local.weekday() in self.dias and self.desde <= local.time() < self.hasta

    def cuando_responden(self, ahora: datetime) -> str:
        """En horario, «en breve»; fuera, el próximo momento en que se atiende."""
        if self.en_atencion(ahora):
            return "en breve"
        local = self._local(ahora)
        hora = f"{self.desde.hour:02d}:{self.desde.minute:02d}"
        if local.weekday() in self.dias and local.time() < self.desde:
            return f"hoy a partir de las {hora}"
        for adelante in range(1, 8):
            dia = (local + timedelta(days=adelante)).weekday()
            if dia in self.dias:
                detalle = "mañana" if adelante == 1 else f"el {_NOMBRES[dia]}"
                return f"el próximo día hábil ({detalle}) a partir de las {hora}"
        return A_LA_BREVEDAD


def leer_horario(texto: str) -> HorarioAtencion | None:
    """Lee `lun-vie 08:00-18:00 America/Argentina/Buenos_Aires`. None si falta o es inválido."""
    coincidencia = _PATRON.match((texto or "").strip().lower().replace("é", "e"))
    if not coincidencia:
        return None
    primero, ultimo, h1, m1, h2, m2, zona = coincidencia.groups()
    if primero not in _DIAS or (ultimo is not None and ultimo not in _DIAS):
        return None
    a = _DIAS.index(primero)
    b = _DIAS.index(ultimo) if ultimo else a
    dias = frozenset(range(a, b + 1)) if a <= b else frozenset([*range(a, 7), *range(0, b + 1)])
    try:
        desde, hasta = time(int(h1), int(m1)), time(int(h2), int(m2))
        # El nombre de la zona distingue mayúsculas: se lee del texto original.
        nombre_zona = next(p for p in texto.split() if p.lower() == zona)
        return HorarioAtencion(dias=dias, desde=desde, hasta=hasta, zona=ZoneInfo(nombre_zona))
    except (ValueError, ZoneInfoNotFoundError, StopIteration):
        return None
