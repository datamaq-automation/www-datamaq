"""src/adapters/leads/gateways/composite_gateway.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
from collections.abc import Collection

from src.domain.leads.ports import NotificationGateway
from src.domain.leads.services.avisos import CANALES_LISTOS, listos


def _no_hay_que_repetirlo(gateway: NotificationGateway, estado: str) -> bool:
    return estado == "sent" or (estado == "skipped" and not gateway.es_alerta_al_equipo)


class CompositeNotificationGateway(NotificationGateway):
    """Agrupa múltiples NotificationGateway para notificar por varios canales (Email, Telegram, etc.)."""

    def __init__(self, gateways: list[NotificationGateway], logger: logging.Logger | None = None):
        self._logger = logger or logging.getLogger(__name__)
        self._gateways = gateways

    async def notify_lead(self, lead_data: dict[str, object]) -> dict[str, object]:
        results: list[dict[str, object]] = []
        ya = set(listos(lead_data))
        medicion = {g.nombre for g in self._gateways if not g.es_alerta_al_equipo}
        # Lo que entregó antes cuenta aunque ese canal ya no esté configurado.
        entregas_de_alerta = [True for nombre in ya if nombre not in medicion]
        faltan: dict[str, str] = {}
        for gateway in self._gateways:
            if gateway.nombre and gateway.nombre in ya:
                continue
            estado = await self._entregar(gateway, lead_data, results)
            if estado == "sent":
                entregas_de_alerta.append(gateway.es_alerta_al_equipo)
            if _no_hay_que_repetirlo(gateway, estado):
                ya.add(gateway.nombre)
            elif gateway.es_alerta_al_equipo:
                faltan[gateway.nombre] = estado
        faltan.pop("", None)
        ya.discard("")
        resultado: dict[str, object] = {"results": results, "faltan": faltan, CANALES_LISTOS: sorted(ya)}
        # "completed" solo si entregó algún canal que avisa al equipo: si no, el outbox debe reintentar.
        # GA4 y Hub no cuentan, salvo que no haya ningún canal de aviso configurado.
        hay_canal_de_alerta = any(gateway.es_alerta_al_equipo for gateway in self._gateways)
        if any(entregas_de_alerta) or (entregas_de_alerta and not hay_canal_de_alerta):
            return {"status": "completed", **resultado}
        return {"status": "failed", "reason": "ningun_canal_de_alerta_entrego", **resultado}

    async def _entregar(
        self, gateway: NotificationGateway, lead_data: dict[str, object], results: list[dict[str, object]]
    ) -> str:
        """El estado que devolvió el canal, o el tipo de la excepción."""
        try:
            res = await gateway.notify_lead(lead_data)
        except Exception as e:
            self._logger.error(  # noqa: TRY400  # sin traceback: httpx incluye la URL con el token del bot
                "[CompositeNotificationGateway] Error en gateway %s: %s", type(gateway).__name__, type(e).__name__
            )
            return type(e).__name__
        results.append(res)
        return str(res.get("status"))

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
