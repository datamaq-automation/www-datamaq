"""src/infrastructure/gateways/datamaq_hub_gateway.py — Gateway para integración webhook con Datamaq Hub (/api/v1/leads/ingest)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from typing import Any

import httpx

from src.application.gateways.notification_gateway import NotificationGateway
from src.infrastructure.settings import config
from src.infrastructure.settings.logger import setup_logger

logger = setup_logger(config.LOGGER_NAME, debug=config.DEBUG)


class DatamaqHubGateway(NotificationGateway):
    """Envía leads entrantes al endpoint de ingest de Datamaq Hub de forma asíncrona y fail-safe."""

    es_alerta_al_equipo = False

    def __init__(self, hub_url: str, api_key: str | None = None, timeout: float = 5.0) -> None:
        self._hub_url = hub_url.rstrip("/")
        self._api_key = api_key
        self._timeout = timeout
        self._endpoint = f"{self._hub_url}/api/v1/leads/ingest"

    async def notify_lead(self, lead_data: dict[str, Any]) -> dict[str, Any]:
        """Inyecta el lead estructurado en Datamaq Hub."""
        headers: dict[str, str] = {
            "Content-Type": "application/json",
            "User-Agent": "www-datamaq/1.0",
        }
        if self._api_key:
            headers["X-Api-Key"] = self._api_key

        # Las claves son las de `IngestLeadDTO` en datamaq-hub
        # (src/application/dtos/leads_dto.py), que están en español. Enviarlas en
        # inglés hacía que el hub respondiera 422 y descartara todos los leads.
        nombre = str(lead_data.get("name") or "").strip()
        if len(nombre) < 2:
            logger.warning(
                "[DatamaqHubGateway] Lead sin nombre utilizable (%r): el hub exige al menos "
                "2 caracteres. Se omite la inyección.",
                nombre,
            )
            return {"status": "skipped", "channel": "datamaq_hub", "reason": "nombre_invalido"}

        payload: dict[str, Any] = {
            "nombre": nombre,
            "email": str(lead_data.get("email") or ""),
            "telefono": str(lead_data.get("phone") or ""),
            "empresa": str(lead_data.get("company") or ""),
            "mensaje": str(lead_data.get("comment") or ""),
            "fuente": str(lead_data.get("traffic_source") or lead_data.get("lead_source") or "web_form"),
            "utm_campaign": str(lead_data.get("utm_campaign") or ""),
        }

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            try:
                response = await client.post(self._endpoint, json=payload, headers=headers)
                if response.status_code < 300:
                    logger.info("[DatamaqHubGateway] Lead inyectado exitosamente en Datamaq Hub")
                    return {"status": "sent", "channel": "datamaq_hub", "status_code": response.status_code}
                else:
                    logger.error(
                        "[DatamaqHubGateway] Datamaq Hub rechazó el lead con status=%s: %s",
                        response.status_code,
                        response.text,
                    )
                    return {"status": "failed", "channel": "datamaq_hub", "status_code": response.status_code}
            except Exception as e:
                logger.warning("[DatamaqHubGateway] Error no bloqueante al comunicar con Datamaq Hub: %s", e)
                return {"status": "error", "channel": "datamaq_hub", "error": str(e)}
