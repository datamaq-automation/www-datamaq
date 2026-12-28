"""tests/e2e/test_telegram_gateway.py"""

from datetime import UTC
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from src.adapters.leads.gateways.composite_gateway import CompositeNotificationGateway
from src.adapters.leads.gateways.telegram_formato import (
    describe_origin,
    detect_in_app_browser,
    format_cookie_status,
    format_local_time,
    parse_device_info,
    referrer_host,
    shorten_page,
)
from src.adapters.leads.gateways.telegram_notification_gateway import TelegramNotificationGateway


@pytest.mark.asyncio
async def test_telegram_notification_gateway_lead_success() -> None:
    gateway = TelegramNotificationGateway(bot_token="test_token", chat_id="123456")
    lead_data = {
        "name": "Juan Perez",
        "email": "juan@empresa.com",
        "phone": "+541122334455",
        "company": "Empresa S.A.",
        "role": "Jefe de Planta",
        "service": "Mantenimiento MT",
        "comment": "Consulta sobre MT",
        "page_location": "https://datamaq.com.ar/industria/energia",
        "traffic_source": "Google Ads (SEM)",
    }

    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        result = await gateway.notify_lead(lead_data)
        assert result["status"] == "sent"
        assert result["channel"] == "telegram"
        assert result["chat_id"] == "123456"
        mock_post.assert_called_once()

        payload = mock_post.call_args[1]["json"]
        text = payload["text"]
        assert "NUEVO LEAD" in text
        assert "Juan Perez" in text
        assert "Empresa S.A." in text
        assert "Jefe de Planta" in text
        assert "juan@empresa.com" in text
        assert "+541122334455" in text
        assert "Mantenimiento MT" in text
        assert "Google Ads (SEM)" in text
        assert "https://datamaq.com.ar/industria/energia" in text
        assert "https://wa.me/541122334455" in text


@pytest.mark.asyncio
async def test_telegram_notification_gateway_lead_clean_minimal() -> None:
    gateway = TelegramNotificationGateway(bot_token="test_token", chat_id="123456")
    lead_data = {
        "name": "Cliente Anónimo",
        "comment": "Solo consulta breve",
    }

    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        result = await gateway.notify_lead(lead_data)
        assert result["status"] == "sent"

        payload = mock_post.call_args[1]["json"]
        text = payload["text"]
        assert "Cliente Anónimo" in text
        assert "Solo consulta breve" in text
        # Verifica que los campos vacíos NO aparecen como "No especificado"
        assert "No especificado" not in text
        assert "No proporcionada" not in text


@pytest.mark.asyncio
async def test_telegram_notification_gateway_whatsapp_click_accepted() -> None:
    gateway = TelegramNotificationGateway(bot_token="test_token", chat_id="123456")
    click_data = {
        "page_location": "https://datamaq.com.ar/industria/energia",
        "traffic_source": "🎯 Google Ads (SEM)",
        "element": "Botón Flotante (FAB)",
        "cookie_consent": "accepted",
        "user_agent": "Mozilla/5.0 (Linux; Android 10; SM-G973F) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/86.0.4240.198 Mobile Safari/537.36",
        "utm_campaign": "calidad-energia",
    }

    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        result = await gateway.notify_whatsapp_click(click_data)
        assert result["status"] == "sent"
        assert result["channel"] == "telegram"

        payload = mock_post.call_args[1]["json"]
        text = payload["text"]
        assert "CLIC EN WHATSAPP (CTA)" in text
        # La página se muestra como path: la landing es el dato, no el dominio.
        assert "/industria/energia" in text
        assert "https://datamaq.com.ar" not in text
        assert "🎯 Google Ads (SEM) — Campaña: calidad-energia" in text
        # El elemento por defecto no aporta: se omite.
        assert "Botón Flotante (FAB)" not in text
        # El consentimiento de cookies es telemetría interna: fuera del mensaje.
        assert "Aceptadas" not in text
        assert "Android Mobile (Chrome)" in text


@pytest.mark.asyncio
async def test_whatsapp_click_no_incluye_estado_de_cookies() -> None:
    """El consentimiento de cookies no cambia ninguna decisión comercial: no va en la alerta."""
    gateway = TelegramNotificationGateway(bot_token="test_token", chat_id="123456")

    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response

        for consent in ("rejected", "accepted", None):
            await gateway.notify_whatsapp_click({"cookie_consent": consent})
            text = mock_post.call_args[1]["json"]["text"]
            assert "🍪" not in text
            assert "Rechazadas" not in text
            assert "Aceptadas" not in text
            assert "No respondido" not in text


def test_device_and_cookie_helpers() -> None:
    assert parse_device_info(None) == "Dispositivo no identificado"
    assert "iPhone" in parse_device_info("Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X)")
    assert "Windows" in parse_device_info("Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/100.0")
    assert format_cookie_status("accepted").startswith("✅")
    assert format_cookie_status("rejected").startswith("❌")
    assert format_cookie_status(None).startswith("⏳")


def test_detect_in_app_browser() -> None:
    assert detect_in_app_browser(None) is None
    assert detect_in_app_browser("Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/100.0") is None
    assert (
        detect_in_app_browser(
            "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Instagram 302.0.0.32.109"
        )
        == "Instagram"
    )
    assert (
        detect_in_app_browser(
            "Mozilla/5.0 (Linux; Android 13; SM-G991B) AppleWebKit/537.36 [FB_IAB/FB4A;FBAV/450.0.0.0;FBAN/FBIOS]"
        )
        == "Facebook/Messenger"
    )


@pytest.mark.asyncio
async def test_telegram_notification_gateway_whatsapp_click_instagram_overrides_directo() -> None:
    gateway = TelegramNotificationGateway(bot_token="test_token", chat_id="123456")
    click_data = {
        "page_location": "https://datamaq.com.ar/industria/energia",
        "traffic_source": "🌐 Tráfico Directo",
        "user_agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) Instagram 302.0.0.32.109",
    }

    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        result = await gateway.notify_whatsapp_click(click_data)
        assert result["status"] == "sent"

        payload = mock_post.call_args[1]["json"]
        text = payload["text"]
        assert "Abierto desde Instagram" in text
        assert "🌐 Tráfico Directo" not in text


@pytest.mark.asyncio
async def test_telegram_notification_gateway_whatsapp_click_instagram_does_not_override_known_source() -> None:
    gateway = TelegramNotificationGateway(bot_token="test_token", chat_id="123456")
    click_data = {
        "page_location": "https://datamaq.com.ar/industria/energia",
        "traffic_source": "🎯 Google Ads (SEM)",
        "user_agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) Instagram 302.0.0.32.109",
    }

    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        await gateway.notify_whatsapp_click(click_data)

        payload = mock_post.call_args[1]["json"]
        text = payload["text"]
        assert "🎯 Google Ads (SEM)" in text
        assert "Abierto desde Instagram" not in text


@pytest.mark.asyncio
async def test_composite_notification_gateway() -> None:
    mock_gw1 = AsyncMock(nombre="correo")
    mock_gw1.notify_lead.return_value = {"status": "sent", "channel": "email"}
    mock_gw1.notify_whatsapp_click.return_value = {"status": "skipped", "channel": "email"}
    mock_gw2 = AsyncMock(nombre="telegram")
    mock_gw2.notify_lead.return_value = {"status": "sent", "channel": "telegram"}
    mock_gw2.notify_whatsapp_click.return_value = {"status": "sent", "channel": "telegram"}

    composite = CompositeNotificationGateway([mock_gw1, mock_gw2])

    result_lead = await composite.notify_lead({"name": "Test"})
    assert result_lead["status"] == "completed"
    assert len(result_lead["results"]) == 2

    result_click = await composite.notify_whatsapp_click({"element": "Hero"})
    assert result_click["status"] == "completed"
    assert len(result_click["results"]) == 2

    mock_gw1.notify_direct_contact.return_value = {"status": "skipped", "channel": "email"}
    mock_gw2.notify_direct_contact.return_value = {"status": "sent", "channel": "telegram"}
    result_direct = await composite.notify_direct_contact({"action": "email_click"})
    assert result_direct["status"] == "completed"
    assert len(result_direct["results"]) == 2


@pytest.mark.asyncio
async def test_telegram_notification_gateway_direct_contact_email_and_copy() -> None:
    gateway = TelegramNotificationGateway(bot_token="test_token", chat_id="123456")
    contact_data = {
        "action": "email_copy",
        "target_value": "info@datamaq.com.ar",
        "page_location": "https://datamaq.com.ar/industria/energia",
        "traffic_source": "📱 Redes Sociales (LinkedIn)",
        "element": "Selección y Copia de Texto",
        "cookie_consent": "accepted",
        "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0",
        "utm_campaign": "retrofit-iot",
    }

    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        result = await gateway.notify_direct_contact(contact_data)
        assert result["status"] == "sent"
        assert result["channel"] == "telegram"

        payload = mock_post.call_args[1]["json"]
        text = payload["text"]
        assert "INTENCIÓN DE CONTACTO DIRECTO" in text
        assert "Copia de Email al Portapapeles (info@datamaq.com.ar)" in text
        assert "/industria/energia" in text
        assert "📱 Redes Sociales (LinkedIn) — Campaña: retrofit-iot" in text
        assert "Selección y Copia de Texto" in text
        assert "Aceptadas" not in text
        assert "Desktop (Chrome / Windows)" in text


# --- Origen honesto: qué se muestra cuando el clasificador del navegador cae en "Directo" ---


def test_referrer_host_extrae_y_normaliza() -> None:
    assert referrer_host(None) is None
    assert referrer_host("") is None
    assert referrer_host("No especificada") is None
    assert referrer_host("https://www.google.com/search?q=telemetria") == "google.com"
    assert referrer_host("https://maps.google.com/") == "maps.google.com"
    assert referrer_host("no-es-una-url") is None


def test_shorten_page_devuelve_el_path() -> None:
    assert shorten_page("https://datamaq.com.ar/landing/telemetria-industrial") == "/landing/telemetria-industrial"
    assert shorten_page("https://datamaq.com.ar") == "/"
    assert shorten_page(None) == "—"
    assert shorten_page("No especificada") == "—"
    # Un path suelto (sin dominio) se devuelve tal cual.
    assert shorten_page("/contacto") == "/contacto"


def test_format_local_time_usa_horario_argentino() -> None:
    from datetime import datetime

    # 02:47 UTC == 23:47 ART del día anterior.
    assert format_local_time(datetime(2026, 9, 4, 2, 47, tzinfo=UTC)) == "23:47"
    # Un datetime naive se interpreta como UTC.
    assert format_local_time(datetime(2026, 9, 4, 12, 0)) == "09:00"


def test_describe_origin_directo_sin_referrer_nombra_las_causas() -> None:
    """Sin referrer no se puede saber el origen; el mensaje lo dice en vez de repetir 'Directo'."""
    origen = describe_origin(traffic_source="🌐 Tráfico Directo", raw_referrer=None)
    assert "sin referrer" in origen
    assert "app de WhatsApp" in origen
    assert "ficha de Google" in origen


def test_describe_origin_directo_con_referrer_muestra_el_host() -> None:
    """El caso de mayor valor: el clasificador dijo 'Directo' pero el referrer sí traía dato."""
    origen = describe_origin(
        traffic_source="🌐 Tráfico Directo",
        raw_referrer="https://maps.google.com/maps?cid=123",
    )
    assert "maps.google.com" in origen
    assert "sin clasificar" in origen
    assert "sin referrer" not in origen


def test_describe_origin_in_app_gana_sobre_el_referrer() -> None:
    origen = describe_origin(
        traffic_source="🌐 Tráfico Directo",
        raw_referrer="https://l.instagram.com/",
        user_agent="Mozilla/5.0 (iPhone) Instagram 302.0.0.32.109",
    )
    assert "Abierto desde Instagram" in origen


def test_describe_origin_fuente_conocida_se_respeta_y_se_enriquece() -> None:
    origen = describe_origin(
        traffic_source="🔍 Búsqueda Orgánica (Google)",
        raw_referrer="https://www.bing.com/search?q=x",
        utm_source="newsletter",
        utm_medium="email",
        gclid="abc123",
    )
    assert origen.startswith("🔍 Búsqueda Orgánica (Google)")
    assert "referrer: bing.com" in origen
    assert "utm: newsletter/email" in origen
    assert "gclid ✓" in origen


def test_describe_origin_no_duplica_la_campana_ya_presente() -> None:
    origen = describe_origin(
        traffic_source="🎯 Google Ads (SEM) — Campaña: calidad-energia",
        utm_campaign="calidad-energia",
    )
    assert origen.count("calidad-energia") == 1


@pytest.mark.asyncio
async def test_whatsapp_click_muestra_el_referrer_que_antes_se_descartaba() -> None:
    """Regresión de la fuga de datos: rawReferrer llegaba a la ruta y nunca al mensaje."""
    gateway = TelegramNotificationGateway(bot_token="test_token", chat_id="123456")
    click_data = {
        "page_location": "https://datamaq.com.ar/landing/telemetria-industrial",
        "traffic_source": "🌐 Tráfico Directo",
        "element": "Botón Flotante (FAB)",
        "raw_referrer": "https://www.google.com/",
        "user_agent": "Mozilla/5.0 (Linux; Android 13; SM-G991B) Mobile Chrome/120.0",
    }

    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        await gateway.notify_whatsapp_click(click_data)
        text = mock_post.call_args[1]["json"]["text"]
        assert "google.com" in text
        assert "Tráfico Directo" not in text
        assert "/landing/telemetria-industrial" in text
        assert "Android Mobile (Chrome)" in text


@pytest.mark.asyncio
async def test_whatsapp_click_conserva_el_elemento_cuando_no_es_el_fab() -> None:
    gateway = TelegramNotificationGateway(bot_token="test_token", chat_id="123456")

    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        await gateway.notify_whatsapp_click({"element": "Hero CTA (Portada / Encabezado)"})
        assert "Hero CTA (Portada / Encabezado)" in mock_post.call_args[1]["json"]["text"]


@pytest.mark.asyncio
async def test_direct_contact_omite_el_elemento_generico() -> None:
    gateway = TelegramNotificationGateway(bot_token="test_token", chat_id="123456")

    mock_response = MagicMock()
    mock_response.raise_for_status.return_value = None

    with patch("httpx.AsyncClient.post", new_callable=AsyncMock) as mock_post:
        mock_post.return_value = mock_response
        await gateway.notify_direct_contact({"action": "phone_click", "element": "Enlace Directo"})
        text = mock_post.call_args[1]["json"]["text"]
        assert "Enlace Directo" not in text
        assert "Clic en Teléfono" in text


def test_parse_device_info_no_confunde_iphone_con_macos() -> None:
    """Los UA de iOS incluyen 'like Mac OS X'; el sistema operativo solo aplica a Desktop."""
    iphone = parse_device_info(
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Version/17.0 Mobile Safari"
    )
    assert iphone == "iPhone (Safari)"
    assert "macOS" not in iphone
    assert (
        parse_device_info("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/120")
        == "Desktop (Chrome / macOS)"
    )


@pytest.mark.asyncio  # type: ignore
async def test_una_consulta_larguisima_entra_en_un_mensaje_de_telegram() -> None:
    gateway = TelegramNotificationGateway(bot_token="t", chat_id="1")  # noqa: S106
    enviar = AsyncMock(return_value={"status": "sent"})
    with patch.object(gateway, "_send_telegram_message", enviar):
        await gateway.notify_lead({"name": "Ana", "phone": "1155551234", "comment": "a" * 12000})
    assert len(enviar.call_args.args[0]) < 4096
