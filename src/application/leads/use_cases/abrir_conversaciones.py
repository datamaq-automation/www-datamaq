"""src/application/leads/use_cases/abrir_conversaciones.py — Cada consulta del formulario abre una conversación en el CRM."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging

from src.domain.leads.entities import ConsultaParaCrm, EstadoCrm
from src.domain.leads.ports import (
    ConsultasCrmRepository,
    CrmGateway,
    CrmInciertoError,
    CrmNoDisponibleError,
    CrmRechazoError,
)

logger = logging.getLogger(__name__)

POR_PASADA = 20
_QUE_PASO = {
    EstadoCrm.INCIERTA: "no se sabe si quedó en Chatwoot: buscala ahí antes de contestar",
    EstadoCrm.FALLIDA: "no está en Chatwoot: contestala desde el aviso",
}


def _registrar(lead_id: str, estado: EstadoCrm, motivo: str) -> None:
    logger.error("[CRM] Consulta %s sin conversación confirmada (%s): %s", lead_id, motivo, _QUE_PASO[estado])


class AbrirConversaciones:
    """La consulta ya está guardada y avisada: si algo falla acá, el visitante y el equipo no pierden nada."""

    def __init__(self, consultas: ConsultasCrmRepository, crm: CrmGateway) -> None:
        self._consultas = consultas
        self._crm = crm

    async def ejecutar(self) -> None:
        for lead_id, estado in await self._consultas.cerrar_vencidas():
            _registrar(lead_id, estado, "venció")
        for _ in range(POR_PASADA):
            consulta = await self._consultas.tomar()
            if consulta is None:
                return
            try:
                await self._abrir(consulta)
            except CrmNoDisponibleError as exc:
                # Las demás darían lo mismo: siguen en la próxima pasada.
                logger.warning("[CRM] Consulta %s: Chatwoot no disponible (%s), se reintenta", consulta.lead_id, exc)
                return

    async def _abrir(self, consulta: ConsultaParaCrm) -> None:
        try:
            contacto = await self._crm.crear_contacto(consulta)
            if not await self._consultas.pasar_a(consulta, EstadoCrm.CREANDO):
                return
            conversacion = await self._crm.crear_conversacion(contacto, consulta)
        except CrmNoDisponibleError as exc:
            await self._consultas.pasar_a(consulta, EstadoCrm.PENDIENTE, str(exc))
            raise
        except CrmRechazoError as exc:
            await self._cerrar(consulta, EstadoCrm.FALLIDA, str(exc))
        except CrmInciertoError as exc:
            await self._cerrar(consulta, EstadoCrm.INCIERTA, str(exc))
        else:
            # Antes de guardarlo: si la base falla justo ahora, el número queda al menos acá.
            logger.info(
                "[CRM] Consulta %s: conversación %s de la cuenta %s",
                consulta.lead_id,
                conversacion.numero,
                conversacion.cuenta,
            )
            await self._consultas.registrar_creada(consulta, conversacion)

    async def _cerrar(self, consulta: ConsultaParaCrm, estado: EstadoCrm, motivo: str) -> None:
        # Primero el registro: si la base falla, al menos queda el error.
        _registrar(consulta.lead_id, estado, motivo)
        await self._consultas.pasar_a(consulta, estado, motivo)
