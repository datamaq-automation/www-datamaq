"""src/infrastructure/composicion/pricing.py — Compone PricingService con o sin telemetría (D23)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from src.adapters.content.gateways.telemetry_pricing_gateway import TelemetryPricingGateway
from src.application.content.use_cases.pricing_service import PricingService
from src.infrastructure.settings import config
from src.infrastructure.settings.logger import setup_logger


def crear_pricing_service(data_dir: str | None = None) -> PricingService:
    """Conecta con datamaq-telemetry solo si hay URL y token explícitos; si no, calcula local."""
    gateway: TelemetryPricingGateway | None = None
    if config.DATAMAQ_TELEMETRY_URL and config.DATAMAQ_INTERNAL_SERVICE_TOKEN:
        gateway = TelemetryPricingGateway(
            base_url=config.DATAMAQ_TELEMETRY_URL,
            service_token=config.DATAMAQ_INTERNAL_SERVICE_TOKEN,
            logger=setup_logger(config.LOGGER_NAME, debug=config.DEBUG),
        )
    return PricingService(data_dir=data_dir, telemetry_gateway=gateway)
