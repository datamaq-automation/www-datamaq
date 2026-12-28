"""src/infrastructure/persistence/repositories/consultas_crm_repository.py — Consultas que esperan su conversación."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import json
from dataclasses import asdict
from datetime import datetime, timedelta

from sqlalchemy import ColumnElement, Insert, and_, func, insert, or_, select, update
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from src.domain.leads.entities import ConsultaParaCrm, EstadoCrm, VinculoCrm
from src.domain.leads.ports import ConsultasCrmRepository
from src.infrastructure.persistence.models.leads import LeadModel as Consulta
from src.infrastructure.persistence.models.leads import LeadNotificationOutboxModel as Fila

CANAL = "chatwoot"
"""La anonimización no vacía estas filas: solo guardan qué hay que borrar a mano en el CRM."""
ENTRE_INTENTOS = timedelta(minutes=5)
"""Más que lo que tardan los pedidos a Chatwoot con sus reintentos."""
PLAZO = timedelta(hours=24)
CANDIDATAS = 20


def encolar_consulta(lead_id: str) -> Insert:
    """Sin los datos de la persona: se leen de `leads` al crear la conversación, y no hay una copia que anonimizar."""
    return insert(Fila).values(
        lead_id=lead_id,
        channel=CANAL,
        payload="{}",
        status=EstadoCrm.PENDIENTE.value,
        attempts=0,
        created_at=func.now(),
    )


async def _ahora(conexion: AsyncConnection) -> datetime:
    """La hora de la base, que es la que escribe `created_at`."""
    ahora: datetime = (await conexion.execute(select(func.now()))).scalar_one()
    return ahora


def _en(estado: EstadoCrm) -> ColumnElement[bool]:
    return and_(Fila.channel == CANAL, Fila.status == estado.value)


class ConsultasCrmRepositorySQL(ConsultasCrmRepository):
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def tomar(self) -> ConsultaParaCrm | None:
        """Primero las que menos se intentaron: una que falla siempre no puede demorar a las demás."""
        async with self._engine.connect() as conexion:
            ahora = await _ahora(conexion)
            candidatas = (
                select(
                    Fila.id, Fila.attempts, Consulta.id, Consulta.name, Consulta.comment, Consulta.email,
                    Consulta.phone, Consulta.company, Consulta.servicio_interes, Consulta.page_location,
                    Consulta.traffic_source,
                )
                .join(Consulta, Consulta.id == Fila.lead_id)
                .where(
                    _en(EstadoCrm.PENDIENTE),
                    Fila.created_at > ahora - PLAZO,
                    or_(Fila.last_attempt_at.is_(None), Fila.last_attempt_at <= ahora - ENTRE_INTENTOS),
                    Consulta.anonymized_at.is_(None),
                )
                .order_by(Fila.attempts, Fila.created_at, Fila.id)
                .limit(CANDIDATAS)
            )  # fmt: skip
            filas = (await conexion.execute(candidatas)).all()
        for fila_id, intentos, *datos in filas:
            # Con dos procesos, el segundo ya no encuentra ese número de intento.
            libre = and_(Fila.id == fila_id, _en(EstadoCrm.PENDIENTE), Fila.attempts == intentos)
            if await self._cambiar(libre, attempts=intentos + 1, last_attempt_at=ahora):
                return ConsultaParaCrm(fila_id, intentos + 1, *datos)
        return None

    async def pasar_a(
        self, consulta: ConsultaParaCrm, estado: EstadoCrm, motivo: str = "", vinculo: VinculoCrm | None = None
    ) -> bool:
        de_este_intento = and_(
            Fila.id == consulta.pendiente_id,
            Fila.attempts == consulta.intento,
            or_(_en(EstadoCrm.PENDIENTE), _en(EstadoCrm.CREANDO)),
        )
        valores: dict[str, object] = {"status": estado.value, "error_message": motivo or None}
        if vinculo is not None:
            valores["payload"] = json.dumps(asdict(vinculo))
        if estado is EstadoCrm.CREADA:
            valores["sent_at"] = func.now()
        return await self._cambiar(de_este_intento, **valores)

    async def cerrar_vencida(self) -> tuple[str, EstadoCrm] | None:
        async with self._engine.connect() as conexion:
            ahora = await _ahora(conexion)
        a_medias = and_(_en(EstadoCrm.CREANDO), Fila.last_attempt_at <= ahora - ENTRE_INTENTOS)
        sin_plazo = and_(_en(EstadoCrm.PENDIENTE), Fila.created_at <= ahora - PLAZO)
        return await self._cerrar(a_medias, EstadoCrm.INCIERTA, "se cortó al crearla") or await self._cerrar(
            sin_plazo, EstadoCrm.FALLIDA, "pasaron 24 horas"
        )

    async def _cerrar(
        self, vencida: ColumnElement[bool], estado: EstadoCrm, motivo: str
    ) -> tuple[str, EstadoCrm] | None:
        async with self._engine.connect() as conexion:
            filas = (await conexion.execute(select(Fila.id, Fila.lead_id).where(vencida).limit(CANDIDATAS))).all()
        for fila_id, lead_id in filas:
            if await self._cambiar(and_(Fila.id == fila_id, vencida), status=estado.value, error_message=motivo):
                return lead_id, estado
        return None

    async def _cambiar(self, condicion: ColumnElement[bool], **valores: object) -> bool:
        async with self._engine.begin() as conexion:
            resultado = await conexion.execute(update(Fila).where(condicion).values(**valores))
        return resultado.rowcount > 0
