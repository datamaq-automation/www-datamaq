"""src/adapters/leads/gateways/email_notification_gateway.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio
import logging
import smtplib
from email.message import EmailMessage
from typing import Any

from src.domain.leads.ports import NotificationGateway


class EmailNotificationGateway(NotificationGateway):
    """Envía notificaciones de nuevos leads por email usando SMTP."""

    def __init__(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        to_email: str,
        base_url: str = "",
        logger: logging.Logger | None = None,
    ):
        self._base_url = base_url
        self._logger = logger or logging.getLogger(__name__)
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._to_email = to_email

    async def notify_lead(self, lead_data: dict[str, Any]) -> dict[str, Any]:
        self._logger.info("[EmailNotificationGateway] Enviando notificación de lead a %s", self._to_email)

        lead_id = lead_data.get("lead_id")
        name = lead_data.get("name", "Sin nombre")
        company = lead_data.get("company")
        service = lead_data.get("servicio_interes") or lead_data.get("service")
        role = lead_data.get("role")
        email = lead_data.get("email")
        phone = lead_data.get("phone")
        traffic_source = lead_data.get("traffic_source") or lead_data.get("source")
        page_location = lead_data.get("page_location")
        comment = lead_data.get("comment", "")

        msg = EmailMessage()
        if lead_id:
            lead_id_short = str(lead_id)[:8]
            subject_entity = (
                str(company).strip()
                if company and str(company).strip() and str(company) not in {"No proporcionada", "No especificada"}
                else str(name).strip()
            )
            subject_service = (
                f" - {str(service).strip()}"
                if service and str(service).strip() and str(service) not in {"No especificado"}
                else ""
            )
            msg["Subject"] = f"[Lead #{lead_id_short}] {subject_entity}{subject_service}"
            msg["X-Lead-ID"] = str(lead_id)
        else:
            msg["Subject"] = f"Nuevo lead de DataMaq: {name}"

        msg["From"] = self._username
        msg["To"] = self._to_email

        if email and str(email).strip() and "@" in str(email) and str(email) not in {"No proporcionado"}:
            msg["Reply-To"] = str(email).strip()

        origin_host = self._base_url.replace("https://", "").replace("http://", "").rstrip("/")
        lines = [f"Nuevo lead B2B recibido desde {origin_host}", ""]
        if lead_id:
            lines.append(f"Lead ID: {str(lead_id)}")
        if name and str(name).strip() and str(name) not in {"No proporcionado", "Sin nombre"}:
            lines.append(f"Nombre: {str(name).strip()}")
        if company and str(company).strip() and str(company) not in {"No proporcionada", "No especificada"}:
            lines.append(f"Empresa: {str(company).strip()}")
        if role and str(role).strip() and str(role) not in {"No especificado"}:
            lines.append(f"Cargo/Rol: {str(role).strip()}")
        if email and str(email).strip() and str(email) not in {"No proporcionado"}:
            lines.append(f"Email: {str(email).strip()}")
        if phone and str(phone).strip() and str(phone) not in {"No proporcionado"}:
            lines.append(f"Teléfono: {str(phone).strip()}")
            phone_clean = "".join(c for c in str(phone) if c.isdigit())
            if phone_clean:
                lines.append(f"WhatsApp directo: https://wa.me/{phone_clean}")
        if service and str(service).strip() and str(service) not in {"No especificado"}:
            lines.append(f"Servicio: {str(service).strip()}")
        if (
            traffic_source
            and str(traffic_source).strip()
            and str(traffic_source) not in {"No especificado", "No especificada"}
        ):
            lines.append(f"Origen: {str(traffic_source).strip()}")
        if page_location and str(page_location).strip() and str(page_location) not in {"No especificada"}:
            lines.append(f"Página: {str(page_location).strip()}")

        if comment and str(comment).strip():
            lines.append("")
            lines.append("Consulta:")
            lines.append(str(comment).strip())

        lines.append("")
        lines.append("---")
        lines.append("Este lead fue registrado en la base de datos de DataMaq.")

        body = "\n".join(lines)
        msg.set_content(body)

        loop = asyncio.get_running_loop()
        try:
            await loop.run_in_executor(
                None,
                self._send_email,
                msg,
            )
            self._logger.info("[EmailNotificationGateway] Notificación enviada a %s", self._to_email)
            return {"status": "sent", "to": self._to_email}
        except Exception as e:
            self._logger.exception("[EmailNotificationGateway] Error al enviar email: %s", type(e).__name__)
            raise

    async def notify_whatsapp_click(self, click_data: dict[str, Any]) -> dict[str, Any]:
        """Los clics en WhatsApp no generan envío de correo electrónico."""
        return {"status": "skipped", "reason": "email_not_sent_for_clicks"}

    def _send_email(self, msg: EmailMessage) -> None:
        with smtplib.SMTP(self._host, self._port, timeout=15) as server:
            server.starttls()
            server.login(self._username, self._password)
            server.send_message(msg)


class ConsoleNotificationGateway(NotificationGateway):
    """Fallback para desarrollo local cuando SMTP no está configurado."""

    def __init__(self, logger: logging.Logger | None = None) -> None:
        self._logger = logger or logging.getLogger(__name__)

    async def notify_lead(self, lead_data: dict[str, Any]) -> dict[str, Any]:
        self._logger.info("[ConsoleNotificationGateway] Lead recibido en modo local: %s", lead_data.get("name"))
        return {"status": "simulated", "to": "console"}

    async def notify_whatsapp_click(self, click_data: dict[str, Any]) -> dict[str, Any]:
        self._logger.info(
            "[ConsoleNotificationGateway] Clic WhatsApp recibido en modo local: %s", click_data.get("element")
        )
        return {"status": "simulated", "to": "console"}
