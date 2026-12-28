"""src/adapters/leads/gateways/email_notification_gateway.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio
import logging
import smtplib
from collections.abc import Collection
from datetime import UTC, datetime
from email.message import EmailMessage

from src.adapters.leads.gateways.telegram_formato import format_local_datetime
from src.domain.leads.ports import NotificationGateway
from src.domain.leads.services.avisos import recibida_si_demorado
from src.domain.leads.value_objects import para_whatsapp

_VALORES_NO_INFORMADOS = frozenset({"No proporcionado", "No proporcionada", "No especificado", "No especificada"})


def _valor_informado(valor: object, extras_ignorados: frozenset[str] = frozenset()) -> str | None:
    """Devuelve el texto limpio si representa un dato real; None si está vacío o es placeholder."""
    if valor is None:
        return None
    texto = str(valor).strip()
    if not texto or texto in _VALORES_NO_INFORMADOS or texto in extras_ignorados:
        return None
    return texto


def _asunto_lead(lead_data: dict[str, object]) -> tuple[str, str | None]:
    """Construye el asunto del correo y el valor opcional del header X-Lead-ID."""
    lead_id = lead_data.get("lead_id")
    name = str(lead_data.get("name", "Sin nombre"))
    if not lead_id:
        return f"Nuevo lead de DataMaq: {name}", None
    company = _valor_informado(lead_data.get("company"))
    service = _valor_informado(lead_data.get("servicio_interes") or lead_data.get("service"))
    subject_entity = company or name.strip()
    subject_service = f" - {service}" if service else ""
    return f"[Lead #{str(lead_id)[:8]}] {subject_entity}{subject_service}", str(lead_id)


def _agregar_campos(lines: list[str], pares: tuple[tuple[str, object, frozenset[str]], ...]) -> None:
    for etiqueta, bruto, extras in pares:
        valor = _valor_informado(bruto, extras)
        if valor:
            lines.append(f"{etiqueta}: {valor}")


def _cuerpo_lead(lead_data: dict[str, object], base_url: str) -> str:
    """Formatea el cuerpo de texto plano con los datos informados del lead."""
    origin_host = base_url.replace("https://", "").replace("http://", "").rstrip("/")
    lines: list[str] = [f"Nuevo lead B2B recibido desde {origin_host}", ""]
    if recibida := recibida_si_demorado(lead_data, datetime.now(UTC)):
        lines += [f"Recibido el {format_local_datetime(recibida)}. Este aviso salió demorado.", ""]

    if lead_data.get("lead_id"):
        lines.append(f"Lead ID: {str(lead_data['lead_id'])}")

    _agregar_campos(
        lines,
        (
            ("Nombre", lead_data.get("name"), frozenset({"Sin nombre"})),
            ("Empresa", lead_data.get("company"), frozenset()),
            ("Cargo/Rol", lead_data.get("role"), frozenset()),
            ("Email", lead_data.get("email"), frozenset()),
        ),
    )

    phone = _valor_informado(lead_data.get("phone"))
    if phone:
        lines.append(f"Teléfono: {phone}")
        whatsapp = para_whatsapp(phone)
        if whatsapp:
            lines.append(f"WhatsApp directo: https://wa.me/{whatsapp}")

    _agregar_campos(
        lines,
        (
            ("Servicio", lead_data.get("servicio_interes") or lead_data.get("service"), frozenset()),
            ("Origen", lead_data.get("traffic_source") or lead_data.get("source"), frozenset()),
            ("Página", lead_data.get("page_location"), frozenset()),
        ),
    )

    comment = str(lead_data.get("comment") or "").strip()
    if comment:
        lines.extend(["", "Consulta:", comment])

    lines.extend(["", "---", "Este lead fue registrado en la base de datos de DataMaq."])
    return "\n".join(lines)


def _construir_mensaje_lead(
    lead_data: dict[str, object],
    username: str,
    to_email: str,
    base_url: str,
) -> EmailMessage:
    """Arma el EmailMessage completo listo para enviar por SMTP."""
    msg = EmailMessage()
    subject, x_lead_id = _asunto_lead(lead_data)
    msg["Subject"] = subject
    if x_lead_id:
        msg["X-Lead-ID"] = x_lead_id
    msg["From"] = username
    msg["To"] = to_email

    email = _valor_informado(lead_data.get("email"))
    if email and "@" in email:
        msg["Reply-To"] = email

    msg.set_content(_cuerpo_lead(lead_data, base_url))
    return msg


class EmailNotificationGateway(NotificationGateway):
    """Envía notificaciones de nuevos leads por email usando SMTP."""

    nombre = "correo"

    def __init__(
        self,
        host: str,
        port: int,
        username: str,
        password: str,
        to_email: str,
        base_url: str = "",
        logger: logging.Logger | None = None,
    ) -> None:
        self._base_url = base_url
        self._logger = logger or logging.getLogger(__name__)
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._to_email = to_email

    async def notify_lead(self, lead_data: dict[str, object]) -> dict[str, object]:
        self._logger.info("[EmailNotificationGateway] Enviando notificación de lead a %s", self._to_email)
        msg = _construir_mensaje_lead(lead_data, self._username, self._to_email, self._base_url)
        loop = asyncio.get_running_loop()
        try:
            await loop.run_in_executor(None, self._send_email, msg)
            self._logger.info("[EmailNotificationGateway] Notificación enviada a %s", self._to_email)
            return {"status": "sent", "to": self._to_email}
        except Exception as e:
            self._logger.error(  # noqa: TRY400  # sin traceback: el mensaje del servidor puede traer direcciones
                "[EmailNotificationGateway] Error al enviar email: %s", type(e).__name__
            )
            raise

    async def enviar_texto(self, asunto: str, cuerpo: str) -> None:
        """Aviso interno que no es un lead. Lanza si no se pudo enviar."""
        msg = EmailMessage()
        msg["Subject"] = asunto
        msg["From"] = self._username
        msg["To"] = self._to_email
        msg.set_content(cuerpo)
        await asyncio.get_running_loop().run_in_executor(None, self._send_email, msg)

    async def avisar_al_equipo(self, asunto: str, cuerpo: str, salvo: Collection[str] = ()) -> bool:
        await self.enviar_texto(asunto, cuerpo)
        return True

    async def notify_whatsapp_click(self, click_data: dict[str, object]) -> dict[str, object]:
        """Los clics en WhatsApp no generan envío de correo electrónico."""
        return {"status": "skipped", "reason": "email_not_sent_for_clicks"}

    def _send_email(self, msg: EmailMessage) -> None:
        aceptado = False
        try:
            with smtplib.SMTP(self._host, self._port, timeout=15) as server:
                server.starttls()
                server.login(self._username, self._password)
                server.send_message(msg)
                aceptado = True
        except smtplib.SMTPException:
            if not aceptado:  # una falla al despedirse no deshace el envío, y reintentar lo duplicaría
                raise


class ConsoleNotificationGateway(NotificationGateway):
    """Fallback para desarrollo local cuando SMTP no está configurado."""

    def __init__(self, logger: logging.Logger | None = None) -> None:
        self._logger = logger or logging.getLogger(__name__)

    async def notify_lead(self, lead_data: dict[str, object]) -> dict[str, object]:
        self._logger.info("[ConsoleNotificationGateway] Consulta recibida en modo local: %s", lead_data.get("lead_id"))
        return {"status": "simulated", "to": "console"}

    async def notify_whatsapp_click(self, click_data: dict[str, object]) -> dict[str, object]:
        self._logger.info(
            "[ConsoleNotificationGateway] Clic WhatsApp recibido en modo local: %s", click_data.get("element")
        )
        return {"status": "simulated", "to": "console"}
