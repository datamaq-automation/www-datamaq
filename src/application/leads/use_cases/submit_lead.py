"""src/application/leads/use_cases/submit_lead.py — Caso de uso para envío de un nuevo lead."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from src.application.leads.notification_gateway import NotificationGateway
from src.domain.leads.entities import Lead
from src.domain.leads.repositories import DuplicateSubmissionError, LeadRepository
from src.domain.leads.value_objects import ContactInfo, LeadSubmissionResult

logger = logging.getLogger(__name__)

# Respaldo de deduplicación para clientes sin submissionKey (decisión 2026-11-23).
VENTANA_DEDUPE_RESPALDO = timedelta(minutes=10)


def _normalizar_email(valor: str | None) -> str | None:
    limpio = (valor or "").strip().lower()
    return limpio or None


def _normalizar_telefono(valor: str | None) -> str | None:
    """Deja solo dígitos y conserva los últimos 10 (número nacional sin +54, 0 de troncal ni 9 móvil)."""
    digitos = re.sub(r"\D", "", valor or "")
    if not digitos:
        return None
    return digitos[-10:] if len(digitos) >= 10 else digitos


def _lead_duplicado_por_respaldo(
    email: str | None,
    phone: str | None,
    candidatos: list[tuple[str, str | None, str | None]],
) -> str | None:
    """Devuelve el id del lead reciente que coincide en correo y teléfono (los presentes en la entrada)."""
    correo = _normalizar_email(email)
    telefono = _normalizar_telefono(phone)
    if correo is None and telefono is None:
        return None
    for lead_id, candidato_email, candidato_phone in candidatos:
        if correo is not None and _normalizar_email(candidato_email) != correo:
            continue
        if telefono is not None and _normalizar_telefono(candidato_phone) != telefono:
            continue
        return lead_id
    return None


@dataclass(frozen=True)
class SubmitLeadInput:
    """Datos de entrada del caso de uso, desacoplados de la capa HTTP."""

    name: str
    comment: str
    first_name: str | None = None
    last_name: str | None = None
    email: str | None = None
    phone: str | None = None
    company: str | None = None
    preferred_contact_channel: str | None = "whatsapp"
    page_location: str | None = None
    traffic_source: str | None = None
    user_agent: str | None = None
    geographic_location: str | None = None
    captcha_token: str | None = None
    gclid: str | None = None
    gbraid: str | None = None
    wbraid: str | None = None
    fbclid: str | None = None
    utm_source: str | None = None
    utm_medium: str | None = None
    utm_campaign: str | None = None
    lead_source: str | None = None
    honeypot: str | None = None
    request_id: str | None = None
    distribuidora: str | None = None
    potencia_kw: str | None = None
    servicio_interes: str | None = None
    utm_term: str | None = None
    utm_content: str | None = None
    submission_key: str | None = None
    cookie_consent: str | None = None
    qualification_status: str | None = None
    rejection_reason: str | None = None


class SubmitLeadUseCase:
    """Orquesta la persistencia y notificación de un lead."""

    def __init__(
        self,
        repository: LeadRepository,
        notification_gateway: NotificationGateway,
    ) -> None:
        self._repository = repository
        self._notification_gateway = notification_gateway

    async def execute(self, input: SubmitLeadInput) -> LeadSubmissionResult:
        """Ejecuta el envío completo: crea la entidad, persiste y notifica."""
        # Protección Honeypot: si el campo señuelo viene completado, descartar silenciosamente
        if input.honeypot and input.honeypot.strip():
            return LeadSubmissionResult(
                status="success",
                lead_id="lead_hp_ignored",
                notifications=["silent_discard"],
                errors=[],
            )

        if input.submission_key is None:
            try:
                candidatos = await self._repository.find_recent_contacts(datetime.utcnow() - VENTANA_DEDUPE_RESPALDO)
            except Exception as exc:  # noqa: BLE001
                # Si la consulta falla, no se bloquea el envío: la persistencia decidirá.
                logger.warning("[SubmitLead] Respaldo de deduplicación no disponible: %s", type(exc).__name__)
                candidatos = []
            original = _lead_duplicado_por_respaldo(input.email, input.phone, candidatos)
            if original is not None:
                logger.info(
                    "[SubmitLead] Duplicado por respaldo en ventana de 10 min: lead_id=%s request_id=%s",
                    original,
                    input.request_id,
                )
                return LeadSubmissionResult(status="duplicate", lead_id=f"lead_{original}", notifications=[], errors=[])

        contact = ContactInfo(
            name=input.name,
            first_name=input.first_name,
            last_name=input.last_name,
            email=input.email,
            phone=input.phone,
            company=input.company,
        )

        es_descartado = input.qualification_status == "descartado"
        lead = Lead.create(
            contact=contact,
            comment=input.comment,
            preferred_contact_channel=input.preferred_contact_channel or "whatsapp",
            page_location=input.page_location,
            traffic_source=input.traffic_source,
            user_agent=input.user_agent,
            geographic_location=input.geographic_location,
            captcha_token=input.captcha_token,
            gclid=input.gclid,
            gbraid=input.gbraid,
            wbraid=input.wbraid,
            fbclid=input.fbclid,
            utm_source=input.utm_source,
            utm_medium=input.utm_medium,
            utm_campaign=input.utm_campaign,
            lead_source=input.lead_source,
            distribuidora=input.distribuidora,
            potencia_kw=input.potencia_kw,
            servicio_interes=input.servicio_interes,
            utm_term=input.utm_term,
            utm_content=input.utm_content,
            status="descartado" if es_descartado else "nuevo",
            rejection_reason=input.rejection_reason if es_descartado else None,
        )

        errors: list[str] = []

        if es_descartado:
            # Descarte silencioso (#185): persiste en BD con status='descartado', sin outbox ni alerta a Telegram/correo.
            try:
                await self._repository.save(lead)
            except Exception as exc:  # noqa: BLE001
                logger.error(  # noqa: TRY400  # sin traceback: el mensaje del driver puede traer PII
                    "[SubmitLead] Persistencia fallida en descarte silencioso: lead_id=%s request_id=%s error=%s",
                    lead.id,
                    input.request_id,
                    type(exc).__name__,
                )
                return LeadSubmissionResult(
                    status="retry_required",
                    lead_id=f"lead_{lead.id}",
                    notifications=[],
                    errors=["persistencia_fallida"],
                )
            return LeadSubmissionResult(
                status="discarded",
                lead_id=f"lead_{lead.id}",
                notifications=[],
                errors=[],
            )

        notification_payload: dict[str, Any] = {
            "lead_id": str(lead.id),
            "name": lead.contact.name,
            "email": lead.contact.email,
            "phone": lead.contact.phone,
            "company": lead.contact.company,
            "comment": lead.comment,
            "page_location": lead.page_location,
            "traffic_source": lead.traffic_source,
            "lead_source": lead.lead_source,
            "utm_source": lead.utm_source,
            "utm_medium": lead.utm_medium,
            "utm_campaign": lead.utm_campaign,
            "utm_term": lead.utm_term,
            "utm_content": lead.utm_content,
            "gclid": lead.gclid,
            "gbraid": lead.gbraid,
            "wbraid": lead.wbraid,
            "fbclid": lead.fbclid,
            "distribuidora": lead.distribuidora,
            "potencia_kw": lead.potencia_kw,
            "servicio_interes": lead.servicio_interes,
            # Viaja en el outbox para que un reintento respete la misma decisión.
            "cookie_consent": input.cookie_consent,
        }

        # Persistencia atómica: lead y alerta pendiente (outbox) en una única transacción (ISO 9001 §8.2.3).
        # Si falla, no queda ni el lead ni la alerta: el visitante recibe error de reintento.
        outbox_id: int | None = None
        persisted = True
        try:
            outbox_id = await self._repository.save_with_outbox(
                lead,
                notification_payload,
                channel="telegram",
                submission_key=input.submission_key,
            )
        except DuplicateSubmissionError as duplicado:
            # Reintento de un envío ya registrado: no se notifica de nuevo (la alerta original sigue en el outbox).
            logger.info(
                "[SubmitLead] Clave de envío ya procesada: lead_id=%s request_id=%s",
                duplicado.lead_id,
                input.request_id,
            )
            return LeadSubmissionResult(
                status="duplicate", lead_id=f"lead_{duplicado.lead_id}", notifications=[], errors=[]
            )
        except Exception as exc:  # noqa: BLE001
            persisted = False
            logger.error(  # noqa: TRY400  # sin traceback: el mensaje del driver puede traer PII
                "[SubmitLead] Persistencia fallida, se notifica igual: lead_id=%s request_id=%s error=%s",
                lead.id,
                input.request_id,
                type(exc).__name__,
            )
            errors.append("persistencia_fallida")

        notifications: list[str] = []

        # El equipo se entera aunque falle la base (incidente 2026-10-09): la notificación no depende de la persistencia.
        try:
            result = await self._notification_gateway.notify_lead(notification_payload)
            if result and result.get("status") in {"sent", "completed"}:
                channel = str(result.get("channel", "telegram"))
                notifications.append(channel)
                if outbox_id is not None:
                    await self._repository.mark_outbox_sent(outbox_id)
            elif outbox_id is not None:
                await self._repository.mark_outbox_failed(outbox_id, "gateway_dispatch_incomplete")
        except Exception as exc:  # noqa: BLE001
            errors.append(str(exc))
            if outbox_id is not None:
                await self._repository.mark_outbox_failed(outbox_id, str(exc))

        if not persisted:
            status = "retry_required"
        else:
            status = "success" if not errors else "partial_success"
        return LeadSubmissionResult(
            status=status,
            lead_id=f"lead_{lead.id}",
            notifications=notifications,
            errors=errors,
        )
