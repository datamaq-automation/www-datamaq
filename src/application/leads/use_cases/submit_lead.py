"""src/application/leads/use_cases/submit_lead.py — Caso de uso para envío de un nuevo lead."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
import re
from collections.abc import Callable, Coroutine
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from src.domain.leads.entities import Lead
from src.domain.leads.ports import LeadRepository, NotificationGateway
from src.domain.leads.services.avisos import RECIBIDA_EN, con_avance, faltantes, motivo_de
from src.domain.leads.value_objects import ContactInfo, DuplicateSubmissionError, LeadSubmissionResult

logger = logging.getLogger(__name__)

Diferir = Callable[[Coroutine[Any, Any, object]], None]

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


def _crear_entidad_lead(input_data: SubmitLeadInput) -> Lead:
    """Construye la entidad de dominio Lead a partir del DTO de entrada."""
    contact = ContactInfo(
        name=input_data.name,
        first_name=input_data.first_name,
        last_name=input_data.last_name,
        email=input_data.email,
        phone=input_data.phone,
        company=input_data.company,
    )
    es_descartado = input_data.qualification_status == "descartado"
    return Lead.create(
        contact=contact,
        comment=input_data.comment,
        preferred_contact_channel=input_data.preferred_contact_channel or "whatsapp",
        page_location=input_data.page_location,
        traffic_source=input_data.traffic_source,
        user_agent=input_data.user_agent,
        geographic_location=input_data.geographic_location,
        gclid=input_data.gclid,
        gbraid=input_data.gbraid,
        wbraid=input_data.wbraid,
        fbclid=input_data.fbclid,
        utm_source=input_data.utm_source,
        utm_medium=input_data.utm_medium,
        utm_campaign=input_data.utm_campaign,
        lead_source=input_data.lead_source,
        distribuidora=input_data.distribuidora,
        potencia_kw=input_data.potencia_kw,
        servicio_interes=input_data.servicio_interes,
        utm_term=input_data.utm_term,
        utm_content=input_data.utm_content,
        status="descartado" if es_descartado else "nuevo",
        rejection_reason=input_data.rejection_reason if es_descartado else None,
    )


def _construir_payload_notificacion(lead: Lead, cookie_consent: str | None) -> dict[str, object]:
    """Serializa el payload que se guarda en outbox y se despacha al gateway de alertas."""
    return {
        "lead_id": str(lead.id),
        RECIBIDA_EN: lead.created_at.isoformat(),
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
        "cookie_consent": cookie_consent,
    }


def _descarte_por_senuelo(input_data: SubmitLeadInput) -> LeadSubmissionResult | None:
    """Un robot completa el campo oculto: se le responde éxito y no se guarda nada."""
    if not (input_data.honeypot or "").strip():
        return None
    return LeadSubmissionResult(
        status="success", lead_id="lead_hp_ignored", notifications=["silent_discard"], errors=[]
    )


def _resultado_final(
    lead: Lead, persistido: bool, notificaciones: list[str], errores_de_aviso: list[str]
) -> LeadSubmissionResult:
    lead_id = f"lead_{lead.id}"
    if not persistido:
        errores = ["persistencia_fallida", *errores_de_aviso]
        return LeadSubmissionResult("retry_required", lead_id, notifications=notificaciones, errors=errores)
    estado = "partial_success" if errores_de_aviso else "success"
    return LeadSubmissionResult(estado, lead_id, notifications=notificaciones, errors=errores_de_aviso)


class SubmitLeadUseCase:
    """Orquesta la persistencia y notificación de un lead."""

    def __init__(
        self,
        repository: LeadRepository,
        notification_gateway: NotificationGateway,
        diferir: Diferir | None = None,
        *,
        abrir_conversacion: bool = False,
    ) -> None:
        """Con `diferir`, los avisos salen después de devolver el resultado (el chat no los espera).

        `abrir_conversacion`: cada consulta nueva queda además en espera de su conversación en el CRM.
        """
        self._repository = repository
        self._notification_gateway = notification_gateway
        self._diferir = diferir
        self._abrir_conversacion = abrir_conversacion

    async def _verificar_duplicado_respaldo(self, input_data: SubmitLeadInput) -> LeadSubmissionResult | None:
        """Comprueba duplicados recientes cuando el cliente no envió submissionKey."""
        if input_data.submission_key is not None:
            return None
        try:
            candidatos = await self._repository.find_recent_contacts(datetime.now(UTC) - VENTANA_DEDUPE_RESPALDO)
        except Exception as exc:  # noqa: BLE001
            # Si la consulta falla, no se bloquea el envío: la persistencia decidirá.
            logger.warning("[SubmitLead] Respaldo de deduplicación no disponible: %s", type(exc).__name__)
            candidatos = []
        original = _lead_duplicado_por_respaldo(input_data.email, input_data.phone, candidatos)
        if original is None:
            return None
        logger.info(
            "[SubmitLead] Duplicado por respaldo en ventana de 10 min: lead_id=%s request_id=%s",
            original,
            input_data.request_id,
        )
        return LeadSubmissionResult(status="duplicate", lead_id=f"lead_{original}", notifications=[], errors=[])

    async def _guardar_descarte_silencioso(self, lead: Lead, request_id: str | None) -> LeadSubmissionResult:
        """Persiste un lead descartado (#185) sin crear outbox ni emitir alertas."""
        try:
            await self._repository.save(lead)
        except Exception as exc:  # noqa: BLE001
            logger.error(  # noqa: TRY400  # sin traceback: el mensaje del driver puede traer PII
                "[SubmitLead] Persistencia fallida en descarte silencioso: lead_id=%s request_id=%s error=%s",
                lead.id,
                request_id,
                type(exc).__name__,
            )
            return LeadSubmissionResult(
                status="retry_required",
                lead_id=f"lead_{lead.id}",
                notifications=[],
                errors=["persistencia_fallida"],
            )
        return LeadSubmissionResult(status="discarded", lead_id=f"lead_{lead.id}", notifications=[], errors=[])

    async def _persistir_con_outbox(
        self,
        lead: Lead,
        payload: dict[str, object],
        input_data: SubmitLeadInput,
    ) -> tuple[int | None, bool, LeadSubmissionResult | None]:
        """Persiste lead + outbox en una transacción (ISO 9001 §8.2.3); ante fallo, permite notificar igual."""
        try:
            outbox_id = await self._repository.save_with_outbox(
                lead,
                payload,
                channel="telegram",
                submission_key=input_data.submission_key,
                abrir_conversacion=self._abrir_conversacion,
            )
            return outbox_id, True, None
        except DuplicateSubmissionError as duplicado:
            logger.info(
                "[SubmitLead] Clave de envío ya procesada: lead_id=%s request_id=%s",
                duplicado.lead_id,
                input_data.request_id,
            )
            duplicado_resp = LeadSubmissionResult(
                status="duplicate", lead_id=f"lead_{duplicado.lead_id}", notifications=[], errors=[]
            )
            return None, True, duplicado_resp
        except Exception as exc:  # noqa: BLE001
            logger.error(  # noqa: TRY400  # sin traceback: el mensaje del driver puede traer PII
                "[SubmitLead] Persistencia fallida, se notifica igual: lead_id=%s request_id=%s error=%s",
                lead.id,
                input_data.request_id,
                type(exc).__name__,
            )
            return None, False, None

    async def _notificar_y_actualizar_outbox(
        self,
        payload: dict[str, object],
        outbox_id: int | None,
    ) -> tuple[list[str], list[str]]:
        """Despacha la alerta al gateway y actualiza el estado del outbox si existe."""
        notifications: list[str] = []
        errors: list[str] = []
        guardado: dict[str, object] | None = None
        try:
            result = await self._notification_gateway.notify_lead(payload)
            guardado = con_avance(payload, result)
            entregado = result.get("status") in {"sent", "completed"}
            if entregado:
                notifications.append(str(result.get("channel", "telegram")))
            motivo = "gateway_dispatch_incomplete"
            if faltan := faltantes(result):
                motivo = motivo_de(faltan)
                errors.append(motivo)
            elif entregado:
                if outbox_id is not None:
                    await self._repository.mark_outbox_sent(outbox_id)
                return notifications, errors
        except Exception as exc:  # noqa: BLE001
            # Solo el tipo: el mensaje de la excepción puede traer datos del pedido.
            motivo = type(exc).__name__
            errors.append(motivo)
        # Fuera del except: si la base también falla, su traceback no arrastra la excepción del aviso.
        if outbox_id is not None:
            await self._anotar_falla(outbox_id, motivo, guardado)
        return notifications, errors

    async def _anotar_falla(self, outbox_id: int, motivo: str, guardado: dict[str, object] | None) -> None:
        """Si no se puede, el visitante no ve un error: la consulta está guardada y el aviso sigue pendiente."""
        try:
            await self._repository.mark_outbox_failed(outbox_id, motivo, payload=guardado)
        except Exception as exc:  # noqa: BLE001
            logger.error(  # noqa: TRY400  # sin traceback: el mensaje del driver puede traer datos
                "[SubmitLead] No se pudo anotar el aviso pendiente: outbox_id=%s error=%s",
                outbox_id,
                type(exc).__name__,
            )

    async def completar(self, input: SubmitLeadInput) -> None:
        """Completa el lead ya registrado con la misma clave de envío (el chat junta datos de a poco)."""
        if input.submission_key is None:
            return
        try:
            await self._repository.completar_por_clave(input.submission_key, _crear_entidad_lead(input))
        except Exception as exc:  # noqa: BLE001
            logger.error("[SubmitLead] No se pudo completar el lead: error=%s", type(exc).__name__)  # noqa: TRY400

    async def execute(self, input: SubmitLeadInput) -> LeadSubmissionResult:
        """Ejecuta el envío completo: valida señuelo/duplicado, persiste y notifica."""
        rechazo = _descarte_por_senuelo(input) or await self._verificar_duplicado_respaldo(input)
        if rechazo is not None:
            return rechazo

        lead = _crear_entidad_lead(input)
        if input.qualification_status == "descartado":
            return await self._guardar_descarte_silencioso(lead, input.request_id)

        payload = _construir_payload_notificacion(lead, input.cookie_consent)
        outbox_id, persisted, respuesta_duplicado = await self._persistir_con_outbox(lead, payload, input)
        if respuesta_duplicado is not None:
            return respuesta_duplicado

        # Solo si quedó en el outbox: ante un reinicio, el worker lo manda. Si no, este aviso es el único registro.
        if self._diferir is not None and outbox_id is not None:
            self._diferir(self._notificar_y_actualizar_outbox(payload, outbox_id))
            return LeadSubmissionResult(status="success", lead_id=f"lead_{lead.id}", notifications=[], errors=[])

        notifications, errores_de_aviso = await self._notificar_y_actualizar_outbox(payload, outbox_id)
        return _resultado_final(lead, persisted, notifications, errores_de_aviso)
