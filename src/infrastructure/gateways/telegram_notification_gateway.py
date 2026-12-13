"""src/infrastructure/gateways/telegram_notification_gateway.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import html
from datetime import UTC, datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlparse

import httpx

from src.application.gateways.notification_gateway import NotificationGateway
from src.infrastructure.settings import config
from src.infrastructure.settings.logger import setup_logger

logger = setup_logger(config.LOGGER_NAME, debug=config.DEBUG)

# Argentina no aplica horario de verano: un offset fijo alcanza y evita depender
# de la base tzdata del sistema.
ART = timezone(timedelta(hours=-3))

# Valores centinela que las rutas y el frontend usan cuando no hay dato real.
_SIN_DATO: frozenset[str] = frozenset({"", "no especificada", "no especificado", "none", "unknown", "null"})

# Elementos por defecto: si el clic viene de estos, el dato no aporta nada al mensaje.
_ELEMENTOS_POR_DEFECTO: frozenset[str] = frozenset({"Botón Flotante (FAB)", "Enlace Directo"})

# Qué significa realmente "Directo" cuando el navegador no mandó referrer.
_DIRECTO_SIN_REFERRER = "Directo — sin referrer (probable app de WhatsApp, ficha de Google o URL guardada)"


def _tiene_dato(valor: Any) -> bool:
    """Indica si un campo del payload trae información aprovechable."""
    return bool(valor) and str(valor).strip().lower() not in _SIN_DATO


def parse_device_info(user_agent: str | None) -> str:
    """Extrae un resumen legible del dispositivo y navegador a partir del User-Agent."""
    if not user_agent or user_agent in {"No especificado", "unknown", "None"}:
        return "Dispositivo no identificado"
    ua = user_agent.lower()
    if "iphone" in ua:
        device = "iPhone"
    elif "ipad" in ua:
        device = "iPad"
    elif "android" in ua:
        device = "Android Mobile" if "mobi" in ua else "Android Tablet"
    elif "mobi" in ua:
        device = "Mobile"
    else:
        device = "Desktop"

    browser = "Navegador Web"
    if "edg" in ua:
        browser = "Edge"
    elif "chrome" in ua or "crios" in ua:
        browser = "Chrome"
    elif "safari" in ua:
        browser = "Safari"
    elif "firefox" in ua or "fxios" in ua:
        browser = "Firefox"

    os_name = ""
    if "windows" in ua:
        os_name = "Windows"
    elif device == "Desktop" and ("macintosh" in ua or "mac os" in ua):
        # Los UA de iPhone/iPad incluyen "like Mac OS X": sin este guard un iPhone
        # se reportaba como macOS.
        os_name = "macOS"
    elif "linux" in ua and "android" not in ua:
        os_name = "Linux"

    if os_name:
        return f"{device} ({browser} / {os_name})"
    return f"{device} ({browser})"


def detect_in_app_browser(user_agent: str | None) -> str | None:
    """Detecta si el clic proviene de un navegador embebido (in-app browser) de Instagram o Facebook/Messenger.

    Limitación conocida: no detecta el navegador de sistema de WhatsApp (no deja marca en el
    User-Agent) y, desde iOS 26, algunas versiones de Facebook ya no incluyen los tokens FBAN/FBAV.
    """
    if not user_agent:
        return None
    ua_lower = user_agent.lower()
    if "instagram" in ua_lower:
        return "Instagram"
    if "fban" in ua_lower or "fbav" in ua_lower or "fb_iab" in ua_lower:
        return "Facebook/Messenger"
    return None


def format_cookie_status(consent: str | None) -> str:
    """Formatea el estado de consentimiento de cookies para el diagnóstico interno.

    Ya no se incluye en el mensaje de Telegram: indica si habrá sesión en Clarity/GA4,
    que es telemetría propia y no cambia ninguna decisión comercial. Se conserva para
    los logs y para el reporte de leads.
    """
    if consent == "accepted":
        return "✅ Aceptadas (Sesión en Clarity & GA4)"
    elif consent == "rejected":
        return "❌ Rechazadas (Solo telemetría directa)"
    return "⏳ No respondido / Pendiente (Solo telemetría directa)"


def format_local_time(moment: datetime | None = None) -> str:
    """Devuelve la hora local de Argentina en formato HH:MM."""
    ahora = moment or datetime.now(tz=ART)
    if ahora.tzinfo is None:
        ahora = ahora.replace(tzinfo=UTC)
    return ahora.astimezone(ART).strftime("%H:%M")


def referrer_host(raw_referrer: str | None) -> str | None:
    """Extrae el host del referrer crudo, sin `www.`. None si no hay referrer utilizable."""
    if not _tiene_dato(raw_referrer):
        return None
    try:
        host = urlparse(str(raw_referrer).strip()).hostname
    except ValueError:
        return None
    if not host:
        return None
    return host[4:] if host.startswith("www.") else host


def shorten_page(page_location: str | None) -> str:
    """Reduce la URL de la página a su path, que es el dato que identifica la landing."""
    if not _tiene_dato(page_location):
        return "—"
    valor = str(page_location).strip()
    try:
        parsed = urlparse(valor)
    except ValueError:
        return valor
    if not parsed.netloc:
        return valor
    return parsed.path or "/"


def describe_origin(
    traffic_source: str | None,
    raw_referrer: str | None = None,
    user_agent: str | None = None,
    utm_source: str | None = None,
    utm_medium: str | None = None,
    utm_campaign: str | None = None,
    gclid: str | None = None,
) -> str:
    """Construye una línea de origen que dice lo que realmente se sabe.

    `🌐 Tráfico Directo` es el bucket de descarte del clasificador del navegador
    (`AttributionTracker.js`): se cae ahí cuando no hubo UTM ni gclid, el referrer no
    matcheó ninguna regla y no había atribución previa guardada. Cuando eso pasa, esta
    función prefiere mostrar el referrer crudo —que el frontend ya envía y hasta ahora
    se descartaba— o nombrar las causas probables, en lugar de repetir "Directo".
    """
    host = referrer_host(raw_referrer)
    in_app = detect_in_app_browser(user_agent)
    fuente = str(traffic_source).strip() if _tiene_dato(traffic_source) else ""
    es_directo = not fuente or "directo" in fuente.lower() or "desconocido" in fuente.lower()

    if es_directo:
        if in_app:
            base = f"📲 Abierto desde {in_app}"
        elif host:
            base = f"🔗 Referido desde {host} (sin clasificar)"
        else:
            base = _DIRECTO_SIN_REFERRER
    else:
        base = fuente
        if host and host not in base:
            base += f" · referrer: {host}"

    detalles: list[str] = []
    if _tiene_dato(utm_campaign) and str(utm_campaign) not in base:
        detalles.append(f"Campaña: {utm_campaign}")
    if _tiene_dato(utm_source) and str(utm_source).lower() not in base.lower():
        medio = f"/{utm_medium}" if _tiene_dato(utm_medium) else ""
        detalles.append(f"utm: {utm_source}{medio}")
    if _tiene_dato(gclid):
        detalles.append("gclid ✓")

    return base + (" — " + " · ".join(detalles) if detalles else "")


class TelegramNotificationGateway(NotificationGateway):
    """Envía notificaciones de nuevos leads y clics de WhatsApp mediante el Bot API de Telegram."""

    def __init__(self, bot_token: str, chat_id: str):
        self._bot_token = bot_token
        self._chat_id = chat_id
        self._api_url = f"https://api.telegram.org/bot{self._bot_token}/sendMessage"

    async def _send_telegram_message(self, message: str) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "chat_id": self._chat_id,
            "text": message,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }

        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                response = await client.post(self._api_url, json=payload)
                response.raise_for_status()
                logger.info("[TelegramNotificationGateway] Notificación enviada exitosamente a Telegram")
                return {"status": "sent", "channel": "telegram", "chat_id": self._chat_id}
            except Exception as e:
                logger.error(  # noqa: TRY400  # sin traceback: httpx incluye la URL con el token del bot
                    "[TelegramNotificationGateway] Error al enviar mensaje a Telegram: %s", type(e).__name__
                )
                raise

    @staticmethod
    def _lineas_de_contexto(data: dict[str, Any]) -> list[str]:
        """Arma las líneas compartidas por las alertas de evento (CTA y contacto directo).

        Cada línea tiene que poder cambiar una decisión: de dónde vino, qué estaba mirando
        y desde qué dispositivo. El consentimiento de cookies queda fuera del mensaje y se
        registra en el log.
        """
        origen = describe_origin(
            traffic_source=data.get("traffic_source"),
            raw_referrer=data.get("raw_referrer"),
            user_agent=data.get("user_agent"),
            utm_source=data.get("utm_source"),
            utm_medium=data.get("utm_medium"),
            utm_campaign=data.get("utm_campaign"),
            gclid=data.get("gclid"),
        )
        lineas: list[str] = [
            f"📍 {html.escape(origen)}",
            f"🌐 {html.escape(shorten_page(data.get('page_location')))}",
        ]

        elemento = data.get("element")
        if _tiene_dato(elemento) and str(elemento).strip() not in _ELEMENTOS_POR_DEFECTO:
            lineas.append(f"🏷️ {html.escape(str(elemento).strip())}")

        lineas.append(f"📱 {html.escape(parse_device_info(data.get('user_agent')))}")
        return lineas

    async def notify_lead(self, lead_data: dict[str, Any]) -> dict[str, Any]:
        """Formatea y envía una notificación limpia de nuevo lead (formulario de contacto)."""
        logger.info(
            "[TelegramNotificationGateway] Enviando notificación de lead a chat Telegram %s",
            self._chat_id,
        )

        name = lead_data.get("name")
        email = lead_data.get("email")
        phone = lead_data.get("phone")
        company = lead_data.get("company")
        role = lead_data.get("role")
        service = lead_data.get("service")
        comment = lead_data.get("comment", "")
        page_location = lead_data.get("page_location")

        phone_clean = "".join(c for c in str(phone) if c.isdigit()) if phone else ""
        wa_link = f"https://wa.me/{phone_clean}" if phone_clean else None

        message_lines = [f"🔔 <b>NUEVO LEAD</b> (Formulario Web) · {format_local_time()}\n"]
        if name and str(name).strip() and str(name) not in {"No proporcionado", "Sin nombre"}:
            message_lines.append(f"👤 <b>Nombre:</b> {html.escape(str(name).strip())}")
        if company and str(company).strip() and str(company) not in {"No proporcionada", "No especificada"}:
            message_lines.append(f"🏢 <b>Empresa:</b> {html.escape(str(company).strip())}")
        if role and str(role).strip() and str(role) not in {"No especificado"}:
            message_lines.append(f"💼 <b>Cargo:</b> {html.escape(str(role).strip())}")
        if email and str(email).strip() and str(email) not in {"No proporcionado"}:
            message_lines.append(f"📧 <b>Email:</b> {html.escape(str(email).strip())}")
        if phone and str(phone).strip() and str(phone) not in {"No proporcionado"}:
            message_lines.append(f"📞 <b>Teléfono:</b> {html.escape(str(phone).strip())}")
        if service and str(service).strip() and str(service) not in {"No especificado"}:
            message_lines.append(f"🛠️ <b>Servicio:</b> {html.escape(str(service).strip())}")
        message_lines.append(
            "📍 <b>Origen:</b> "
            + html.escape(
                describe_origin(
                    traffic_source=lead_data.get("traffic_source"),
                    raw_referrer=lead_data.get("raw_referrer"),
                    user_agent=lead_data.get("user_agent"),
                    utm_source=lead_data.get("utm_source"),
                    utm_medium=lead_data.get("utm_medium"),
                    utm_campaign=lead_data.get("utm_campaign"),
                    gclid=lead_data.get("gclid"),
                )
            )
        )
        if page_location and str(page_location).strip() and str(page_location) not in {"No especificada"}:
            message_lines.append(f"🌐 <b>Página:</b> {html.escape(str(page_location).strip())}")
        if comment and str(comment).strip():
            message_lines.append(f"\n💬 <b>Consulta:</b>\n<i>{html.escape(str(comment).strip())}</i>\n")
        if wa_link:
            message_lines.append(f'📲 <b>Contacto rápido:</b> <a href="{wa_link}">Abrir Chat WhatsApp</a>')

        message = "\n".join(message_lines)
        return await self._send_telegram_message(message)

    async def notify_whatsapp_click(self, click_data: dict[str, Any]) -> dict[str, Any]:
        """Formatea y envía una alerta de clic en el CTA de WhatsApp con el origen real."""
        logger.info(
            "[TelegramNotificationGateway] Enviando notificación de clic en WhatsApp a Telegram %s (cookies=%s)",
            self._chat_id,
            format_cookie_status(click_data.get("cookie_consent")),
        )

        message_lines = [f"⚡ <b>CLIC EN WHATSAPP (CTA)</b> · {format_local_time()}\n"]
        message_lines.extend(self._lineas_de_contexto(click_data))

        message = "\n".join(message_lines)
        return await self._send_telegram_message(message)

    async def notify_direct_contact(self, contact_data: dict[str, Any]) -> dict[str, Any]:
        """Formatea y envía una alerta instantánea cuando un usuario clickea o copia email/teléfono."""
        logger.info(
            "[TelegramNotificationGateway] Enviando notificación de contacto directo a Telegram %s (cookies=%s)",
            self._chat_id,
            format_cookie_status(contact_data.get("cookie_consent")),
        )
        action = contact_data.get("action") or "direct_contact"
        target_value = contact_data.get("target_value") or config.NOTIFICATION_EMAIL

        action_labels: dict[str, str] = {
            "email_click": f"Clic en Email ({target_value})",
            "email_copy": f"Copia de Email al Portapapeles ({target_value})",
            "phone_click": f"Clic en Teléfono ({target_value})",
            "phone_copy": f"Copia de Teléfono al Portapapeles ({target_value})",
        }
        action_text = action_labels.get(action, f"Contacto Directo: {action}")

        message_lines = [f"📧 <b>INTENCIÓN DE CONTACTO DIRECTO</b> · {format_local_time()}\n"]
        message_lines.append(f"🔘 <b>Acción:</b> {html.escape(str(action_text))}")
        message_lines.extend(self._lineas_de_contexto(contact_data))

        message = "\n".join(message_lines)
        return await self._send_telegram_message(message)


class CompositeNotificationGateway(NotificationGateway):
    """Agrupa múltiples NotificationGateway para notificar por varios canales (Email, Telegram, etc.)."""

    def __init__(self, gateways: list[NotificationGateway]):
        self._gateways = gateways

    async def notify_lead(self, lead_data: dict[str, Any]) -> dict[str, Any]:
        results: list[dict[str, Any]] = []
        entregas_de_alerta: list[bool] = []  # una por canal que entregó: ¿ese canal avisa al equipo?
        for gateway in self._gateways:
            try:
                res = await gateway.notify_lead(lead_data)
                results.append(res)
                if res.get("status") == "sent":
                    entregas_de_alerta.append(gateway.es_alerta_al_equipo)
            except Exception as e:
                logger.error(  # noqa: TRY400  # sin traceback: httpx incluye la URL con el token del bot
                    "[CompositeNotificationGateway] Error en gateway %s: %s",
                    type(gateway).__name__,
                    type(e).__name__,
                )
        # "completed" solo si entregó algún canal que avisa al equipo: si no, el outbox debe reintentar.
        # GA4 y Hub no cuentan, salvo que no haya ningún canal de aviso configurado.
        hay_canal_de_alerta = any(gateway.es_alerta_al_equipo for gateway in self._gateways)
        if any(entregas_de_alerta) or (entregas_de_alerta and not hay_canal_de_alerta):
            return {"status": "completed", "results": results}
        return {"status": "failed", "reason": "ningun_canal_de_alerta_entrego", "results": results}

    async def notify_whatsapp_click(self, click_data: dict[str, Any]) -> dict[str, Any]:
        results: list[dict[str, Any]] = []
        for gateway in self._gateways:
            try:
                res = await gateway.notify_whatsapp_click(click_data)
                results.append(res)
            except Exception as e:
                logger.error(  # noqa: TRY400  # sin traceback: httpx incluye la URL con el token del bot
                    "[CompositeNotificationGateway] Error en gateway %s: %s",
                    type(gateway).__name__,
                    type(e).__name__,
                )
        return {"status": "completed", "results": results}

    async def notify_direct_contact(self, contact_data: dict[str, Any]) -> dict[str, Any]:
        results: list[dict[str, Any]] = []
        for gateway in self._gateways:
            try:
                res = await gateway.notify_direct_contact(contact_data)
                results.append(res)
            except Exception as e:
                logger.error(  # noqa: TRY400  # sin traceback: httpx incluye la URL con el token del bot
                    "[CompositeNotificationGateway] Error en gateway %s: %s",
                    type(gateway).__name__,
                    type(e).__name__,
                )
        return {"status": "completed", "results": results}
