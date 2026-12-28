"""src/infrastructure/persistence/repositories/esperas_repository.py — Esperas del chat en la base de la web."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import ColumnElement, CursorResult, and_, delete, insert, or_, select, update
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.ext.asyncio import AsyncEngine

from src.domain.chat.entities import Espera
from src.domain.chat.ports import EsperasRepository
from src.infrastructure.persistence.models.chat import ChatEsperaModel as Fila

CANDIDATAS = 20
INTENTOS = 3
_BLOQUEO_MUTUO = 1213


def _sin_zona(momento: datetime) -> datetime:
    """UTC y en segundos enteros: DATETIME de MySQL redondea, y después la comparación no coincidiría."""
    return momento.astimezone(UTC).replace(tzinfo=None, microsecond=0)


def _es(espera: Espera) -> ColumnElement[bool]:
    """La misma espera: si la persona escribió en el medio, vence a otra hora y ya no coincide."""
    return and_(Fila.conversacion_id == espera.conversacion_id, Fila.vence_en == _sin_zona(espera.vence))


class EsperasRepositorySQL(EsperasRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def _ejecutar(self, sentencia: Any) -> int:
        """Una transacción por sentencia. Si MySQL la corta por un bloqueo mutuo ya la deshizo entera: se repite."""
        for _ in range(INTENTOS - 1):
            try:
                return await self._intentar(sentencia)
            except OperationalError as exc:
                if getattr(exc.orig, "args", ())[:1] != (_BLOQUEO_MUTUO,):
                    raise
        return await self._intentar(sentencia)

    async def _intentar(self, sentencia: Any) -> int:
        async with self._engine.begin() as conexion:
            resultado: CursorResult[Any] = await conexion.execute(sentencia)
            return resultado.rowcount

    async def anotar(self, conversacion_id: int, vence: datetime) -> None:
        valores: dict[str, Any] = {"vence_en": _sin_zona(vence), "tomada_hasta": None}
        renovar = update(Fila).where(Fila.conversacion_id == conversacion_id).values(**valores)
        if await self._ejecutar(renovar):
            return
        try:
            await self._ejecutar(insert(Fila).values(conversacion_id=conversacion_id, **valores))
        except IntegrityError:
            # Otro proceso la anotó entre las dos sentencias.
            await self._ejecutar(renovar)

    async def tomar_vencida(self, ahora: datetime, plazo: timedelta) -> Espera | None:
        momento, hasta = _sin_zona(ahora), _sin_zona(ahora + plazo)
        libre = or_(Fila.tomada_hasta.is_(None), Fila.tomada_hasta <= momento)
        candidatas = (
            select(Fila.conversacion_id, Fila.vence_en)
            .where(Fila.vence_en <= momento, libre)
            .order_by(Fila.vence_en)
            .limit(CANDIDATAS)
        )
        async with self._engine.connect() as conexion:
            filas = (await conexion.execute(candidatas)).all()
        for conversacion_id, vence in filas:
            espera = Espera(conversacion_id, vence.replace(tzinfo=UTC))
            # Con dos procesos, el segundo UPDATE no encuentra la fila libre.
            if await self._ejecutar(update(Fila).where(_es(espera), libre).values(tomada_hasta=hasta)):
                return espera
        return None

    async def postergar(self, espera: Espera, vence: datetime) -> None:
        await self._ejecutar(update(Fila).where(_es(espera)).values(vence_en=_sin_zona(vence), tomada_hasta=None))

    async def borrar(self, espera: Espera) -> None:
        await self._ejecutar(delete(Fila).where(_es(espera)))

    async def descartar_anteriores(self, limite: datetime) -> int:
        return await self._ejecutar(delete(Fila).where(Fila.vence_en < _sin_zona(limite)))
