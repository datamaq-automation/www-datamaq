"""src/infrastructure/gateways/pricing_factory.py — Compone PricingService con o sin telemetría (D23)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from src.application.content.pricing_service import PricingService
from src.infrastructure.gateways.telemetry_pricing_gateway import TelemetryPricingGateway
from src.infrastructure.settings import config


def crear_pricing_service(data_dir: str | None = None) -> PricingService:
    """Conecta con datamaq-telemetry solo si hay URL y token explícitos; si no, calcula local."""
    gateway: TelemetryPricingGateway | None = None
    if config.DATAMAQ_TELEMETRY_URL and config.DATAMAQ_INTERNAL_SERVICE_TOKEN:
        gateway = TelemetryPricingGateway()
    return PricingService(data_dir=data_dir, telemetry_gateway=gateway)
