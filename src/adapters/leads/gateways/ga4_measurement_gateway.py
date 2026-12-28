"""src/adapters/leads/gateways/ga4_measurement_gateway.py — Gateway de Server-Side Tracking para Google Analytics 4 vía Measurement Protocol."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging

import httpx

from src.domain.leads.ports import NotificationGateway

# Único valor que habilita el envío a Google (mismo que guarda CookieManager al aceptar).
CONSENTIMIENTO_ACEPTADO = "accepted"


def _omitido_sin_consentimiento(data: dict[str, object]) -> dict[str, object] | None:
    """Fail-closed: sin consentimiento explícito del visitante no se envía nada a Google."""
    if data.get("cookie_consent") == CONSENTIMIENTO_ACEPTADO:
        return None
    return {"status": "skipped", "channel": "ga4_measurement_protocol", "reason": "sin_consentimiento"}


def _campania(data: dict[str, object]) -> dict[str, object]:
    """Parámetros de campaña, solo los que llegaron con dato."""
    parametros = {"campaign": data.get("utm_campaign"), "gclid": data.get("gclid")}
    return {nombre: valor for nombre, valor in parametros.items() if valor}


class GA4MeasurementGateway(NotificationGateway):
    """Envía eventos de conversión directamente a GA4 mediante Measurement Protocol.

    Solo envía si el visitante aceptó las cookies (`cookie_consent` = "accepted").
    """

    es_alerta_al_equipo = False
    nombre = "ga4"

    def __init__(
        self,
        measurement_id: str,
        api_secret: str,
        timeout: float = 5.0,
        base_url: str = "",
        logger: logging.Logger | None = None,
    ) -> None:
        self._base_url = base_url
        self._logger = logger or logging.getLogger(__name__)
        self._measurement_id = measurement_id
        self._api_secret = api_secret
        self._timeout = timeout
        self._endpoint = f"https://www.google-analytics.com/mp/collect?measurement_id={self._measurement_id}&api_secret={self._api_secret}"

    async def notify_lead(self, lead_data: dict[str, object]) -> dict[str, object]:
        """Envía el evento generate_lead a GA4 del lado del servidor."""
        if omitido := _omitido_sin_consentimiento(lead_data):
            return omitido
        client_id = lead_data.get("client_id") or "555.datamaq_server"

        event_params: dict[str, object] = {
            "lead_source": lead_data.get("lead_source") or "formulario_contacto",
            "traffic_source": lead_data.get("traffic_source") or "direct",
            "page_location": lead_data.get("page_location") or self._base_url,
            "engagement_time_msec": 100,
            # Distingue este envío server-to-server (client_id fijo, sin sesión real)
            # del evento homónimo que gtag.js ya manda del lado del cliente, para que
            # los reportes de GA4 no cuenten cada lead dos veces.
            "tracking_source": "server_side_backup",
        }
        event_params.update(_campania(lead_data))

        payload: dict[str, object] = {
            "client_id": client_id,
            "events": [
                {
                    "name": "generate_lead_server",
                    "params": event_params,
                }
            ],
        }

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            try:
                response = await client.post(self._endpoint, json=payload)
                if response.status_code < 300:
                    self._logger.info("[GA4MeasurementGateway] Evento generate_lead_server enviado exitosamente a GA4")
                    return {
                        "status": "sent",
                        "channel": "ga4_measurement_protocol",
                        "status_code": response.status_code,
                    }
                else:
                    self._logger.warning(
                        "[GA4MeasurementGateway] Respuesta no exitosa de GA4: status=%s, body=%s",
                        response.status_code,
                        response.text,
                    )
                    return {
                        "status": "failed",
                        "channel": "ga4_measurement_protocol",
                        "status_code": response.status_code,
                    }
            except Exception as e:
                self._logger.warning(
                    "[GA4MeasurementGateway] Error no bloqueante al enviar a GA4: %s", type(e).__name__
                )
                return {"status": "error", "channel": "ga4_measurement_protocol", "error": type(e).__name__}

    async def notify_whatsapp_click(self, click_data: dict[str, object]) -> dict[str, object]:
        """Envía el evento whatsapp_click a GA4 del lado del servidor."""
        if omitido := _omitido_sin_consentimiento(click_data):
            return omitido
        client_id = "555.datamaq_server"
        event_params: dict[str, object] = {
            "event_category": "engagement",
            "event_label": click_data.get("element") or "whatsapp_cta",
            "page_location": click_data.get("page_location") or self._base_url,
            "traffic_source": click_data.get("traffic_source") or "direct",
            "engagement_time_msec": 50,
            # Ídem notify_lead: nombre distinto al evento "whatsapp_click" de gtag.js
            # para no duplicar/contaminar el conteo real por fuente en GA4.
            "tracking_source": "server_side_backup",
        }
        event_params.update(_campania(click_data))

        payload: dict[str, object] = {
            "client_id": client_id,
            "events": [
                {
                    "name": "whatsapp_click_server",
                    "params": event_params,
                }
            ],
        }

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            try:
                response = await client.post(self._endpoint, json=payload)
                return {
                    "status": "sent" if response.status_code < 300 else "failed",
                    "channel": "ga4_measurement_protocol",
                }
            except Exception as e:
                self._logger.warning(
                    "[GA4MeasurementGateway] Error no bloqueante en whatsapp_click: %s", type(e).__name__
                )
                return {"status": "error", "channel": "ga4_measurement_protocol", "error": type(e).__name__}
