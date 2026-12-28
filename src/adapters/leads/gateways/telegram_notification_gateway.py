"""src/adapters/leads/gateways/telegram_notification_gateway.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import html
import logging
from typing import Any

import httpx

# Argentina no aplica horario de verano: un offset fijo alcanza y evita depender
# de la base tzdata del sistema.
from src.adapters.leads.gateways.telegram_formato import (
    _ELEMENTOS_POR_DEFECTO,
    _tiene_dato,
    describe_origin,
    format_cookie_status,
    format_local_time,
    parse_device_info,
    shorten_page,
)
from src.domain.leads.ports import NotificationGateway
from src.domain.leads.value_objects import para_whatsapp

CONSULTA_MAXIMA = 3000
"""Telegram rechaza mensajes de más de 4096 caracteres. La consulta completa queda en la base."""


def _recortar(consulta: str) -> str:
    return consulta if len(consulta) <= CONSULTA_MAXIMA else f"{consulta[:CONSULTA_MAXIMA]}… (sigue en la base)"


class TelegramNotificationGateway(NotificationGateway):
    """Envía notificaciones de nuevos leads y clics de WhatsApp mediante el Bot API de Telegram."""

    def __init__(
        self, bot_token: str, chat_id: str, notification_email: str = "", logger: logging.Logger | None = None
    ):
        self._notification_email = notification_email
        self._logger = logger or logging.getLogger(__name__)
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
                self._logger.info("[TelegramNotificationGateway] Notificación enviada exitosamente a Telegram")
                return {"status": "sent", "channel": "telegram", "chat_id": self._chat_id}
            except Exception as e:
                self._logger.error(  # noqa: TRY400  # sin traceback: httpx incluye la URL con el token del bot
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
        self._logger.info(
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

        whatsapp = para_whatsapp(str(phone or ""))
        wa_link = f"https://wa.me/{whatsapp}" if whatsapp else None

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
            message_lines.append(f"\n💬 <b>Consulta:</b>\n<i>{html.escape(_recortar(str(comment).strip()))}</i>\n")
        if wa_link:
            message_lines.append(f'📲 <b>Contacto rápido:</b> <a href="{wa_link}">Abrir Chat WhatsApp</a>')

        message = "\n".join(message_lines)
        return await self._send_telegram_message(message)

    async def notify_whatsapp_click(self, click_data: dict[str, Any]) -> dict[str, Any]:
        """Formatea y envía una alerta de clic en el CTA de WhatsApp con el origen real."""
        self._logger.info(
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
        self._logger.info(
            "[TelegramNotificationGateway] Enviando notificación de contacto directo a Telegram %s (cookies=%s)",
            self._chat_id,
            format_cookie_status(contact_data.get("cookie_consent")),
        )
        action = contact_data.get("action") or "direct_contact"
        target_value = contact_data.get("target_value") or self._notification_email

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
