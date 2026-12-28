"""src/adapters/leads/gateways/telegram_notification_gateway.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import html
import logging
from collections.abc import Collection
from datetime import UTC, datetime

import httpx

# Argentina no aplica horario de verano: un offset fijo alcanza y evita depender
# de la base tzdata del sistema.
from src.adapters.leads.gateways.telegram_formato import (
    _ELEMENTOS_POR_DEFECTO,
    _tiene_dato,
    describe_origin,
    format_cookie_status,
    format_local_datetime,
    format_local_time,
    parse_device_info,
    shorten_page,
)
from src.domain.leads.ports import NotificationGateway
from src.domain.leads.services.avisos import recibida_si_demorado
from src.domain.leads.value_objects import para_whatsapp

CONSULTA_MAXIMA = 3000
"""Telegram rechaza mensajes de más de 4096 caracteres. La consulta completa queda en la base."""


def _recortar(consulta: str) -> str:
    return consulta if len(consulta) <= CONSULTA_MAXIMA else f"{consulta[:CONSULTA_MAXIMA]}… (sigue en la base)"


# Campo del lead, rótulo y textos de relleno que no se muestran.
_DATOS_DEL_LEAD: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("name", "👤 <b>Nombre:</b>", ("No proporcionado", "Sin nombre")),
    ("company", "🏢 <b>Empresa:</b>", ("No proporcionada", "No especificada")),
    ("role", "💼 <b>Cargo:</b>", ("No especificado",)),
    ("email", "📧 <b>Email:</b>", ("No proporcionado",)),
    ("phone", "📞 <b>Teléfono:</b>", ("No proporcionado",)),
    ("service", "🛠️ <b>Servicio:</b>", ("No especificado",)),
)


def _linea(rotulo: str, valor: object, sin_dato: tuple[str, ...]) -> list[str]:
    """La línea del dato, o ninguna si está vacío o trae un texto de relleno."""
    texto = str(valor or "")
    if not texto.strip() or texto in sin_dato:
        return []
    return [f"{rotulo} {html.escape(texto.strip())}"]


def _dato(data: dict[str, object], campo: str) -> str | None:
    valor = data.get(campo)
    return valor if isinstance(valor, str) else None


def _origen(data: dict[str, object]) -> str:
    return describe_origin(
        traffic_source=_dato(data, "traffic_source"),
        raw_referrer=_dato(data, "raw_referrer"),
        user_agent=_dato(data, "user_agent"),
        utm_source=_dato(data, "utm_source"),
        utm_medium=_dato(data, "utm_medium"),
        utm_campaign=_dato(data, "utm_campaign"),
        gclid=_dato(data, "gclid"),
    )


class TelegramNotificationGateway(NotificationGateway):
    """Envía notificaciones de nuevos leads y clics de WhatsApp mediante el Bot API de Telegram."""

    nombre = "telegram"

    def __init__(
        self, bot_token: str, chat_id: str, notification_email: str = "", logger: logging.Logger | None = None
    ):
        self._notification_email = notification_email
        self._logger = logger or logging.getLogger(__name__)
        self._bot_token = bot_token
        self._chat_id = chat_id
        self._api_url = f"https://api.telegram.org/bot{self._bot_token}/sendMessage"

    async def _send_telegram_message(self, message: str) -> dict[str, object]:
        payload: dict[str, object] = {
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
    def _lineas_de_contexto(data: dict[str, object]) -> list[str]:
        """Arma las líneas compartidas por las alertas de evento (CTA y contacto directo).

        Cada línea tiene que poder cambiar una decisión: de dónde vino, qué estaba mirando
        y desde qué dispositivo. El consentimiento de cookies queda fuera del mensaje y se
        registra en el log.
        """
        lineas: list[str] = [
            f"📍 {html.escape(_origen(data))}",
            f"🌐 {html.escape(shorten_page(_dato(data, 'page_location')))}",
        ]

        elemento = data.get("element")
        if _tiene_dato(elemento) and str(elemento).strip() not in _ELEMENTOS_POR_DEFECTO:
            lineas.append(f"🏷️ {html.escape(str(elemento).strip())}")

        lineas.append(f"📱 {html.escape(parse_device_info(_dato(data, 'user_agent')))}")
        return lineas

    async def notify_lead(self, lead_data: dict[str, object]) -> dict[str, object]:
        """Formatea y envía una notificación limpia de nuevo lead (formulario de contacto)."""
        self._logger.info(
            "[TelegramNotificationGateway] Enviando notificación de lead a chat Telegram %s",
            self._chat_id,
        )

        recibida = recibida_si_demorado(lead_data, datetime.now(UTC))
        cuando = f"recibido el {format_local_datetime(recibida)}, aviso demorado" if recibida else format_local_time()
        lineas = [f"🔔 <b>NUEVO LEAD</b> (Formulario Web) · {cuando}\n"]
        for campo, rotulo, sin_dato in _DATOS_DEL_LEAD:
            lineas.extend(_linea(rotulo, lead_data.get(campo), sin_dato))
        lineas.append(f"📍 <b>Origen:</b> {html.escape(_origen(lead_data))}")
        lineas.extend(_linea("🌐 <b>Página:</b>", lead_data.get("page_location"), ("No especificada",)))
        consulta = str(lead_data.get("comment") or "").strip()
        if consulta:
            lineas.append(f"\n💬 <b>Consulta:</b>\n<i>{html.escape(_recortar(consulta))}</i>\n")
        whatsapp = para_whatsapp(str(lead_data.get("phone") or ""))
        if whatsapp:
            lineas.append(f'📲 <b>Contacto rápido:</b> <a href="https://wa.me/{whatsapp}">Abrir Chat WhatsApp</a>')
        return await self._send_telegram_message("\n".join(lineas))

    async def avisar_al_equipo(self, asunto: str, cuerpo: str, salvo: Collection[str] = ()) -> bool:
        await self._send_telegram_message(f"⚠️ <b>{html.escape(asunto)}</b>\n{html.escape(cuerpo)}")
        return True

    async def notify_whatsapp_click(self, click_data: dict[str, object]) -> dict[str, object]:
        """Formatea y envía una alerta de clic en el CTA de WhatsApp con el origen real."""
        self._logger.info(
            "[TelegramNotificationGateway] Enviando notificación de clic en WhatsApp a Telegram %s (cookies=%s)",
            self._chat_id,
            format_cookie_status(_dato(click_data, "cookie_consent")),
        )

        message_lines = [f"⚡ <b>CLIC EN WHATSAPP (CTA)</b> · {format_local_time()}\n"]
        message_lines.extend(self._lineas_de_contexto(click_data))

        message = "\n".join(message_lines)
        return await self._send_telegram_message(message)

    async def notify_direct_contact(self, contact_data: dict[str, object]) -> dict[str, object]:
        """Formatea y envía una alerta instantánea cuando un usuario clickea o copia email/teléfono."""
        self._logger.info(
            "[TelegramNotificationGateway] Enviando notificación de contacto directo a Telegram %s (cookies=%s)",
            self._chat_id,
            format_cookie_status(_dato(contact_data, "cookie_consent")),
        )
        action = _dato(contact_data, "action") or "direct_contact"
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
