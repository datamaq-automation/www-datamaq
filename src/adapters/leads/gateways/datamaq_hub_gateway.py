"""src/adapters/leads/gateways/datamaq_hub_gateway.py — Gateway para integración webhook con Datamaq Hub (/api/v1/leads/ingest)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging

import httpx

from src.domain.leads.ports import NotificationGateway


def _texto(data: dict[str, object], campo: str) -> str:
    return str(data.get(campo) or "")


def _datos_para_el_hub(nombre: str, lead_data: dict[str, object]) -> dict[str, str]:
    """Las claves son las de `IngestLeadDTO` en datamaq-hub (src/application/dtos/leads_dto.py), en español.

    Enviarlas en inglés hacía que el hub respondiera 422 y descartara todos los leads.
    """
    return {
        "nombre": nombre,
        "email": _texto(lead_data, "email"),
        "telefono": _texto(lead_data, "phone"),
        "empresa": _texto(lead_data, "company"),
        "mensaje": _texto(lead_data, "comment"),
        "fuente": _texto(lead_data, "traffic_source") or _texto(lead_data, "lead_source") or "web_form",
        "utm_campaign": _texto(lead_data, "utm_campaign"),
    }


class DatamaqHubGateway(NotificationGateway):
    """Envía leads entrantes al endpoint de ingest de Datamaq Hub de forma asíncrona y fail-safe."""

    es_alerta_al_equipo = False
    nombre = "hub"

    def __init__(
        self, hub_url: str, api_key: str | None = None, timeout: float = 5.0, logger: logging.Logger | None = None
    ) -> None:
        self._logger = logger or logging.getLogger(__name__)
        self._hub_url = hub_url.rstrip("/")
        self._api_key = api_key
        self._timeout = timeout
        self._endpoint = f"{self._hub_url}/api/v1/leads/ingest"

    async def notify_lead(self, lead_data: dict[str, object]) -> dict[str, object]:
        """Inyecta el lead estructurado en Datamaq Hub."""
        headers: dict[str, str] = {
            "Content-Type": "application/json",
            "User-Agent": "www-datamaq/1.0",
        }
        if self._api_key:
            headers["X-Api-Key"] = self._api_key

        nombre = str(lead_data.get("name") or "").strip()
        if len(nombre) < 2:
            self._logger.warning(
                "[DatamaqHubGateway] Consulta %s sin nombre utilizable: el hub exige al menos "
                "2 caracteres. Se omite la inyección.",
                lead_data.get("lead_id"),
            )
            return {"status": "skipped", "channel": "datamaq_hub", "reason": "nombre_invalido"}

        payload = _datos_para_el_hub(nombre, lead_data)

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            try:
                response = await client.post(self._endpoint, json=payload, headers=headers)
                if response.status_code < 300:
                    self._logger.info("[DatamaqHubGateway] Lead inyectado exitosamente en Datamaq Hub")
                    return {"status": "sent", "channel": "datamaq_hub", "status_code": response.status_code}
                else:
                    self._logger.error(
                        # Sin el cuerpo: una respuesta de validación puede repetir los datos de la consulta.
                        "[DatamaqHubGateway] Datamaq Hub rechazó el lead con status=%s",
                        response.status_code,
                    )
                    return {"status": "failed", "channel": "datamaq_hub", "status_code": response.status_code}
            except Exception as e:
                self._logger.warning(
                    "[DatamaqHubGateway] Error no bloqueante al comunicar con Datamaq Hub: %s", type(e).__name__
                )
                return {"status": "error", "channel": "datamaq_hub", "error": type(e).__name__}
