"""src/application/leads/use_cases/abrir_conversaciones.py — Cada consulta del formulario abre una conversación en el CRM."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
from collections.abc import Awaitable, Callable

from src.domain.leads.entities import ConsultaParaCrm, EstadoCrm
from src.domain.leads.exceptions import CrmInciertoError, CrmNoDisponibleError, CrmRechazoError
from src.domain.leads.ports import ConsultasCrmRepository, CrmGateway

logger = logging.getLogger(__name__)

Proteger = Callable[[Awaitable[bool]], Awaitable[bool]]

POR_PASADA = 20
_QUE_PASO = {
    EstadoCrm.INCIERTA: "no se sabe si quedó en Chatwoot: buscala ahí antes de contestar",
    EstadoCrm.FALLIDA: "no está en Chatwoot: contestala desde el aviso",
}


async def _directo(trabajo: Awaitable[bool]) -> bool:
    return await trabajo


def _registrar(lead_id: str, estado: EstadoCrm, motivo: str) -> None:
    logger.error("[CRM] Consulta %s sin conversación confirmada (%s): %s", lead_id, motivo, _QUE_PASO[estado])


class AbrirConversaciones:
    """La consulta ya está guardada y avisada: si algo falla acá, el visitante y el equipo no pierden nada."""

    def __init__(self, consultas: ConsultasCrmRepository, crm: CrmGateway) -> None:
        self._consultas = consultas
        self._crm = crm

    async def ejecutar(self, proteger: Proteger = _directo) -> None:
        """Una pasada. `proteger` envuelve cada consulta, para que un apagado termine la que está en curso y no tome otra."""
        while await proteger(self._cerrar_vencida()):
            pass
        for _ in range(POR_PASADA):
            if not await proteger(self._siguiente()):
                return

    async def _cerrar_vencida(self) -> bool:
        # De a una, con su registro: es el único aviso, y una falla de la base no puede llevárselo.
        vencida = await self._consultas.cerrar_vencida()
        if vencida is not None:
            _registrar(*vencida, "venció")
        return vencida is not None

    async def _siguiente(self) -> bool:
        """False si no hay más o si Chatwoot no responde: las demás darían lo mismo y siguen en la próxima pasada."""
        consulta = await self._consultas.tomar()
        if consulta is None:
            return False
        try:
            await self._abrir(consulta)
        except CrmNoDisponibleError as exc:
            logger.warning("[CRM] Consulta %s: Chatwoot no disponible (%s), se reintenta", consulta.lead_id, exc)
            return False
        return True

    async def _abrir(self, consulta: ConsultaParaCrm) -> None:
        try:
            vinculo = await self._crm.crear_contacto(consulta)
            # El contacto ya existe: se anota aunque después falle la conversación.
            if not await self._consultas.pasar_a(consulta, EstadoCrm.CREANDO, vinculo=vinculo):
                return
            vinculo = await self._crm.crear_conversacion(vinculo, consulta)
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
                vinculo.conversacion,
                vinculo.cuenta,
            )
            await self._consultas.pasar_a(consulta, EstadoCrm.CREADA, vinculo=vinculo)

    async def _cerrar(self, consulta: ConsultaParaCrm, estado: EstadoCrm, motivo: str) -> None:
        # Primero el registro: si la base falla, al menos queda el error.
        _registrar(consulta.lead_id, estado, motivo)
        await self._consultas.pasar_a(consulta, estado, motivo)
