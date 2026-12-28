"""tests/unit/test_composicion_leads.py — La composición entrega a cada canal su configuración y el logger."""

from typing import Any

import pytest

from src.infrastructure.composicion import leads
from src.infrastructure.settings.config import config

_VALORES: dict[str, Any] = {
    "BASE_URL": "https://ejemplo.test",
    "SMTP_USERNAME": "usuario",
    "SMTP_PASSWORD": "clave-de-prueba",
    "NOTIFICATION_EMAIL": "avisos@ejemplo.test",
    "TELEGRAM_BOT_TOKEN": "token-de-prueba",
    "TELEGRAM_CHAT_ID": "1",
    "GA4_MEASUREMENT_ID": "G-PRUEBA",
    "GA4_API_SECRET": "secreto-de-prueba",
    "IS_STAGING": False,
    "NOINDEX_ALL": False,
    "DATAMAQ_HUB_URL": "https://hub.ejemplo.test",
}


def test_cada_canal_recibe_configuracion_y_logger(monkeypatch: pytest.MonkeyPatch) -> None:
    for nombre, valor in _VALORES.items():
        monkeypatch.setattr(config, nombre, valor)

    compuesto = leads.get_notification_gateway()

    canales: dict[str, Any] = {type(g).__name__: g for g in vars(compuesto)["_gateways"]}
    assert set(canales) == {
        "EmailNotificationGateway",
        "TelegramNotificationGateway",
        "GA4MeasurementGateway",
        "DatamaqHubGateway",
    }
    assert vars(canales["EmailNotificationGateway"])["_base_url"] == "https://ejemplo.test"
    assert vars(canales["GA4MeasurementGateway"])["_base_url"] == "https://ejemplo.test"
    assert vars(canales["TelegramNotificationGateway"])["_notification_email"] == "avisos@ejemplo.test"
    todos: list[Any] = [compuesto, *canales.values()]
    for canal in todos:
        assert vars(canal)["_logger"] is leads.logger
