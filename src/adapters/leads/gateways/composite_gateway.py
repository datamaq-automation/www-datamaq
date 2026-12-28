"""src/adapters/leads/gateways/composite_gateway.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
from collections.abc import Collection

from src.domain.leads.ports import NotificationGateway
from src.domain.leads.services.avisos import pendientes


# Argentina no aplica horario de verano: un offset fijo alcanza y evita depender
# de la base tzdata del sistema.
class CompositeNotificationGateway(NotificationGateway):
    """Agrupa múltiples NotificationGateway para notificar por varios canales (Email, Telegram, etc.)."""

    def __init__(self, gateways: list[NotificationGateway], logger: logging.Logger | None = None):
        self._logger = logger or logging.getLogger(__name__)
        self._gateways = gateways

    async def notify_lead(self, lead_data: dict[str, object]) -> dict[str, object]:
        results: list[dict[str, object]] = []
        entregas_de_alerta: list[bool] = []  # una por canal que entregó: ¿ese canal avisa al equipo?
        solo = pendientes(lead_data)
        canales = self._gateways if solo is None else [g for g in self._gateways if g.nombre in solo]
        if not canales:
            return {"status": "completed", "results": results}  # el que faltaba ya no está configurado
        faltan = {g.nombre for g in canales if g.es_alerta_al_equipo and g.nombre}
        for gateway in canales:
            try:
                res = await gateway.notify_lead(lead_data)
                results.append(res)
                if res.get("status") == "sent":
                    entregas_de_alerta.append(gateway.es_alerta_al_equipo)
                    faltan.discard(gateway.nombre)
            except Exception as e:
                self._logger.error(  # noqa: TRY400  # sin traceback: httpx incluye la URL con el token del bot
                    "[CompositeNotificationGateway] Error en gateway %s: %s",
                    type(gateway).__name__,
                    type(e).__name__,
                )
        # "completed" solo si entregó algún canal que avisa al equipo: si no, el outbox debe reintentar.
        # GA4 y Hub no cuentan, salvo que no haya ningún canal de aviso configurado.
        hay_canal_de_alerta = any(gateway.es_alerta_al_equipo for gateway in self._gateways)
        if any(entregas_de_alerta) or (entregas_de_alerta and not hay_canal_de_alerta):
            return {"status": "completed", "results": results, "faltan": sorted(faltan)}
        return {
            "status": "failed",
            "reason": "ningun_canal_de_alerta_entrego",
            "results": results,
            "faltan": sorted(faltan),
        }

    async def avisar_al_equipo(self, asunto: str, cuerpo: str, salvo: Collection[str] = ()) -> bool:
        salio = False
        for gateway in self._gateways:
            if not gateway.es_alerta_al_equipo or gateway.nombre in salvo:
                continue
            try:
                salio = await gateway.avisar_al_equipo(asunto, cuerpo) or salio
            except Exception as e:
                self._logger.error(  # noqa: TRY400  # sin traceback: httpx incluye la URL con el token del bot
                    "[CompositeNotificationGateway] Error en gateway %s: %s",
                    type(gateway).__name__,
                    type(e).__name__,
                )
        return salio

    async def notify_whatsapp_click(self, click_data: dict[str, object]) -> dict[str, object]:
        results: list[dict[str, object]] = []
        for gateway in self._gateways:
            try:
                res = await gateway.notify_whatsapp_click(click_data)
                results.append(res)
            except Exception as e:
                self._logger.error(  # noqa: TRY400  # sin traceback: httpx incluye la URL con el token del bot
                    "[CompositeNotificationGateway] Error en gateway %s: %s",
                    type(gateway).__name__,
                    type(e).__name__,
                )
        return {"status": "completed", "results": results}

    async def notify_direct_contact(self, contact_data: dict[str, object]) -> dict[str, object]:
        results: list[dict[str, object]] = []
        for gateway in self._gateways:
            try:
                res = await gateway.notify_direct_contact(contact_data)
                results.append(res)
            except Exception as e:
                self._logger.error(  # noqa: TRY400  # sin traceback: httpx incluye la URL con el token del bot
                    "[CompositeNotificationGateway] Error en gateway %s: %s",
                    type(gateway).__name__,
                    type(e).__name__,
                )
        return {"status": "completed", "results": results}
