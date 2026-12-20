# src/infrastructure/gateways/telemetry_pricing_gateway.py
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Gateway cliente para el servicio de presupuesto de datamaq-telemetry (D23)."""

from __future__ import annotations

from typing import Any

import httpx

from src.application.content.pricing_dto import PresupuestoCalculadoDTO
from src.infrastructure.settings import config
from src.infrastructure.settings.logger import setup_logger

logger = setup_logger(config.LOGGER_NAME, debug=config.DEBUG)


class TelemetryPricingGateway:
    """Cliente HTTP resiliente para consultar la API de presupuestos de datamaq-telemetry."""

    def __init__(
        self,
        base_url: str | None = None,
        service_token: str | None = None,
        timeout: float = 3.0,
    ) -> None:
        self._base_url = (base_url or config.DATAMAQ_TELEMETRY_URL or "").rstrip("/")
        self._service_token = service_token or config.DATAMAQ_INTERNAL_SERVICE_TOKEN
        self._timeout = timeout
        self._endpoint = f"{self._base_url}/api/v1/presupuestos/obra"

    def calcular_presupuesto_obra(
        self,
        codigos_subitems: list[str] | None = None,
        cp: str | None = None,
        aplico_diagnostico_previo: bool = False,
        telefono_cliente: str | None = None,
    ) -> PresupuestoCalculadoDTO | None:
        """Invoca el endpoint remoto de telemetría de forma síncrona y segura con fallback."""
        payload: dict[str, Any] = {
            "codigos_subitems": codigos_subitems,
            "cp": cp,
            "aplico_diagnostico_previo": aplico_diagnostico_previo,
            "telefono_cliente": telefono_cliente,
        }
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "www-datamaq/1.0",
        }
        if self._service_token:
            headers["X-Service-Token"] = self._service_token

        try:
            with httpx.Client(timeout=self._timeout) as client:
                response = client.post(self._endpoint, json=payload, headers=headers)
                if response.status_code == 200:
                    # Validación estricta: una respuesta incompleta cae al cálculo local, nunca a montos en cero.
                    return PresupuestoCalculadoDTO.model_validate(response.json())
                logger.warning(
                    "[TelemetryPricingGateway] Respuesta no exitosa de telemetría: %s - %s",
                    response.status_code,
                    response.text,
                )
                return None
        except Exception as err:
            logger.warning("[TelemetryPricingGateway] Error al conectar con telemetría: %s", err)
            return None
