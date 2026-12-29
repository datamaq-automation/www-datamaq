"""src/infrastructure/fastapi/routers/contact_routes.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from hashlib import sha256
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, Response

from src.application.leads.dtos.lead_dto import (
    ContactSubmitPayload,
    DirectContactPayload,
    WhatsAppClickPayload,
)
from src.application.leads.use_cases.submit_lead import SubmitLeadInput
from src.domain.leads.entities import AtribucionDelLead, Lead
from src.domain.leads.ports import LeadRepository, NotificationGateway
from src.domain.leads.value_objects import ContactInfo, LeadSubmissionResult
from src.infrastructure.composicion.leads import crear_submit_lead
from src.infrastructure.external.turnstile_verifier import verificar_token
from src.infrastructure.fastapi.dependencies import (
    get_lead_repository,
    get_notification_gateway,
    respuesta_publica,
)
from src.infrastructure.fastapi.metrics import registry
from src.infrastructure.fastapi.middleware import get_client_ip
from src.infrastructure.fastapi.utils.red import ip_recortada
from src.infrastructure.settings.config import config
from src.infrastructure.settings.logger import setup_logger

router = APIRouter()
logger = setup_logger(config.LOGGER_NAME, debug=config.DEBUG)

# Caché en memoria para dedupe de clics CTA (ventana de 60s)
# Estructura: {cta_hash: timestamp_of_last_click}
_cta_click_dedup_cache: dict[str, datetime] = {}
_DEDUP_WINDOW_SECONDS = 60


def _client_ip(request: Request) -> str:
    """IP del visitante: `CF-Connecting-IP` (detrás de Cloudflare), `X-Forwarded-For` o socket."""
    return get_client_ip(request)


def _is_cta_click_duplicate(page_location: str, element: str, user_agent: str, client_ip: str = "unknown") -> bool:
    """Verifica si el clic CTA es duplicado dentro de la ventana de dedupe (60s).

    La clave incluye la IP para no descartar clics de visitantes distintos con el mismo user agent.
    """
    click_key = sha256(f"{page_location}:{element}:{user_agent}:{client_ip}".encode()).hexdigest()
    now = datetime.now(UTC)

    # Limpiar entradas antiguas (tolera timestamps naive inyectados por tests existentes).
    expired_keys = [
        k
        for k, t in _cta_click_dedup_cache.items()
        if (now - (t.replace(tzinfo=UTC) if t.tzinfo is None else t)).total_seconds() > _DEDUP_WINDOW_SECONDS
    ]
    for k in expired_keys:
        del _cta_click_dedup_cache[k]

    # Verificar si es duplicado
    if click_key in _cta_click_dedup_cache:
        logger.debug("[_is_cta_click_duplicate] Clic duplicado detectado: %s", click_key)
        return True

    # Registrar este clic
    _cta_click_dedup_cache[click_key] = now
    return False


@router.api_route("/contact", methods=["GET", "HEAD"])
async def contact_page() -> Response:
    return respuesta_publica("/contact")


def _format_extra_comment_details(payload: ContactSubmitPayload) -> str:
    """Extrae y formatea requisitos técnicos adicionales para preservación en texto."""
    details: list[str] = []
    comment = payload.comment
    potencia = payload.potencia_kw or payload.potenciaKw
    servicio = payload.servicio_interes or payload.servicioInteres

    candidates: list[tuple[str | None, str]] = [
        (payload.distribuidora, f"Distribuidora: {payload.distribuidora}"),
        (potencia, f"Potencia: {potencia} kW"),
        (servicio, f"Servicio: {servicio}"),
    ]
    for value, label in candidates:
        if value and label not in comment:
            details.append(label)

    return f"[{' | '.join(details)}]" if details else ""


def _build_lead_input(payload: ContactSubmitPayload, request_id: str) -> SubmitLeadInput:
    """Construye el objeto SubmitLeadInput a partir del payload del formulario."""
    extra_prefix = _format_extra_comment_details(payload)
    comment = (
        f"{extra_prefix}\n{payload.comment}" if extra_prefix and payload.comment else (extra_prefix or payload.comment)
    )

    return SubmitLeadInput(
        name=payload.name,
        comment=comment,
        first_name=payload.firstName,
        last_name=payload.lastName,
        email=payload.email,
        phone=payload.phone,
        company=payload.company,
        preferred_contact_channel=payload.preferredContactChannel,
        page_location=payload.pageLocation,
        traffic_source=payload.trafficSource,
        user_agent=payload.userAgent,
        geographic_location=payload.geographicLocation,
        gclid=payload.gclid,
        gbraid=payload.gbraid,
        wbraid=payload.wbraid,
        fbclid=payload.fbclid,
        utm_source=payload.utmSource,
        utm_medium=payload.utmMedium,
        utm_campaign=payload.utmCampaign,
        lead_source=payload.leadSource,
        honeypot=payload.empresa_verificacion or payload.website_url_hp,
        request_id=request_id,
        submission_key=payload.submissionKey,
        cookie_consent=payload.cookieConsent,
        distribuidora=payload.distribuidora,
        potencia_kw=payload.potencia_kw or payload.potenciaKw,
        servicio_interes=payload.servicio_interes or payload.servicioInteres,
        utm_term=payload.utm_term or payload.utmTerm,
        utm_content=payload.utm_content or payload.utmContent,
        qualification_status="descartado" if payload.qualificationStatus == "descartado" else None,
        rejection_reason=payload.rejectionReason,
    )


def _is_honeypot_triggered(payload: ContactSubmitPayload) -> bool:
    """Verifica si alguno de los campos señuelo honeypot fue completado por un bot."""
    return bool(
        (payload.empresa_verificacion and payload.empresa_verificacion.strip())
        or (payload.website_url_hp and payload.website_url_hp.strip())
    )


async def _ejecutar_envio(
    payload: ContactSubmitPayload,
    request_id: str,
    repository: LeadRepository,
    notification_gateway: NotificationGateway,
) -> dict[str, Any] | JSONResponse:
    use_case = crear_submit_lead(
        repository, notification_gateway, abrir_conversacion=config.formulario_en_chatwoot_habilitado()
    )
    result = await use_case.execute(_build_lead_input(payload, request_id))
    logger.info(
        "[submit_contact] Lead procesado: submission_id=%s, status=%s, request_id=%s",
        result.submission_id,
        result.submit_status,
        request_id,
    )
    return _respuesta_de_envio(result)


def _respuesta_de_envio(result: LeadSubmissionResult) -> dict[str, Any] | JSONResponse:
    """Traduce el estado del envío a HTTP: 201 nuevo, 200 duplicado, 503 reintento."""
    cuerpo: dict[str, Any] = {
        "requestId": result.request_id,
        "submissionId": result.submission_id,
        "submitStatus": result.submit_status,
    }
    if result.submit_status == "duplicate":
        # Reintento de un envío ya registrado: sin notificar de nuevo ni contar un lead nuevo.
        return JSONResponse(status_code=200, content=cuerpo)
    if result.submit_status == "retry_required":
        # Sin persistencia no hay lead registrado: el visitante reintenta (no es un "success").
        cuerpo["submissionId"] = None
        return JSONResponse(status_code=503, content=cuerpo, headers={"Retry-After": "60"})
    registry.leads_created_total.inc()
    if result.submit_status == "partial_success":
        registry.smtp_send_failures_total.inc()
    return cuerpo


@router.post("/api/v1/contact", status_code=201, response_model=None)
async def submit_contact(
    request: Request,
    payload: ContactSubmitPayload,
    repository: LeadRepository = Depends(get_lead_repository),
    notification_gateway: NotificationGateway = Depends(get_notification_gateway),
) -> dict[str, Any] | JSONResponse:
    request_id: str = str(getattr(request.state, "request_id", "unknown"))
    logger.info("[submit_contact] Recibiendo POST /api/v1/contact (request_id=%s)", request_id)

    client_ip = get_client_ip(request)
    if not await verificar_token(payload.captchaToken, client_ip):
        logger.warning(
            "[submit_contact] Anti-bot inválido (red=%s, request_id=%s)", ip_recortada(client_ip), request_id
        )
        raise HTTPException(status_code=400, detail="Verificación anti-bot inválida o expirada")

    if _is_honeypot_triggered(payload):
        logger.warning("[submit_contact] Honeypot activado. Descarte silencioso (request_id=%s)", request_id)
        return {"requestId": request_id, "submissionId": "lead_hp_ignored", "submitStatus": "success"}

    logger.debug(
        "[submit_contact] Payload validado: name=%s, email=%s, phone=%s",
        bool(payload.name),
        bool(payload.email),
        bool(payload.phone),
    )

    try:
        return await _ejecutar_envio(payload, request_id, repository, notification_gateway)
    except Exception:
        logger.exception("[submit_contact] Error inesperado al procesar lead (request_id=%s)", request_id)
        raise HTTPException(status_code=500, detail="Error interno del servidor")


def _atribucion(payload: WhatsAppClickPayload | DirectContactPayload) -> AtribucionDelLead:
    """Campaña y referrer del clic, con los nombres que usan el lead y el aviso."""
    return {
        "gclid": payload.gclid,
        "gbraid": payload.gbraid,
        "wbraid": payload.wbraid,
        "utm_source": payload.utmSource,
        "utm_medium": payload.utmMedium,
        "utm_campaign": payload.utmCampaign,
        # Sin el referrer crudo, todo clic sin UTM se reportaría en Telegram como "Tráfico Directo".
        "raw_referrer": payload.rawReferrer,
    }


def _lead_de_whatsapp(payload: WhatsAppClickPayload, clic: dict[str, Any]) -> Lead:
    return Lead.create(
        contact=ContactInfo(name=f"⚡ Clic en {clic['element']}", email=None, phone=None, company=None),
        comment=f"Usuario hizo clic en {clic['element']} desde la página: {clic['page_location']}",
        preferred_contact_channel="whatsapp",
        page_location=clic["page_location"],
        traffic_source=clic["traffic_source"],
        user_agent=clic["user_agent"],
        lead_source="whatsapp_cta",
        landing_slug=payload.landingSlug,
        cta_element=payload.ctaElement,
        **_atribucion(payload),
    )


def _lead_de_contacto_directo(payload: DirectContactPayload, clic: dict[str, Any]) -> Lead:
    destino = clic["target_value"]
    es_email = "email" in payload.action
    descripcion = {
        "email_click": f"Clic en Email mailto ({destino})",
        "email_copy": f"Copia de Email al portapapeles ({destino})",
        "phone_click": f"Clic en Teléfono tel ({destino})",
        "phone_copy": f"Copia de Teléfono al portapapeles ({destino})",
    }.get(payload.action, f"Interacción directa ({payload.action}) con {destino}")
    return Lead.create(
        contact=ContactInfo(
            name=f"⚡ {descripcion}",
            email=destino if es_email else None,
            phone=destino if "phone" in payload.action else None,
            company=None,
        ),
        comment=f"Usuario interactuó con datos de contacto ({descripcion}) desde la página: {clic['page_location']}",
        preferred_contact_channel="email" if es_email else "phone",
        page_location=clic["page_location"],
        traffic_source=clic["traffic_source"],
        user_agent=clic["user_agent"],
        lead_source=f"direct_contact_{payload.action}",
        landing_slug=payload.landingSlug,
        cta_element=payload.ctaElement,
        **_atribucion(payload),
    )


async def _persistir_clic(repository: LeadRepository, crear_lead: Callable[[], Lead], evento: str) -> str | None:
    """Guarda el clic y devuelve su id. Si falla, lo registra y sigue: el aviso sale igual."""
    try:
        lead = crear_lead()
        await repository.save(lead)
        logger.info("[%s] Clic persistido: lead_id=lead_%s", evento, lead.id)
        registry.cta_clicks_total.inc()
        return f"lead_{lead.id}"
    except Exception as e:
        logger.error("[%s] Error al persistir el clic: error_type=%s", evento, type(e).__name__)  # noqa: TRY400  # sin traceback: el mensaje del driver puede traer PII
        return None


async def _avisar_clic(
    notificar: Callable[[dict[str, Any]], Awaitable[object]], datos: dict[str, Any], evento: str
) -> None:
    try:
        await notificar(datos)
    except Exception as e:
        logger.warning("[%s] Error no bloqueante al notificar: %s", evento, type(e).__name__)


def _respuesta_de_clic(lead_id: str | None) -> dict[str, Any]:
    respuesta: dict[str, Any] = {"status": "ok", "tracked": True}
    if lead_id:
        respuesta["leadId"] = lead_id
    return respuesta


@router.post("/api/v1/events/whatsapp-click", status_code=200)
async def track_whatsapp_click(
    request: Request,
    payload: WhatsAppClickPayload | None = None,
    repository: LeadRepository = Depends(get_lead_repository),
    notification_gateway: NotificationGateway = Depends(get_notification_gateway),
) -> dict[str, Any]:
    evento = "track_whatsapp_click"
    logger.info("[%s] Recibiendo evento click en WhatsApp", evento)
    datos = payload or WhatsAppClickPayload.model_validate({})
    clic: dict[str, Any] = {
        "page_location": datos.pageLocation or request.headers.get("referer", "No especificada"),
        "traffic_source": datos.trafficSource or "Botón WhatsApp CTA",
        "element": datos.element or "Botón Flotante (FAB)",
        "cookie_consent": datos.cookieConsent,
        "user_agent": request.headers.get("user-agent", "No especificado"),
        **_atribucion(datos),
    }
    if _is_cta_click_duplicate(clic["page_location"], clic["element"], clic["user_agent"], _client_ip(request)):
        logger.info("[%s] Clic duplicado descartado (dedupe)", evento)
        return {"status": "ok", "tracked": True, "duplicate": True}

    lead_id = await _persistir_clic(repository, lambda: _lead_de_whatsapp(datos, clic), evento)
    await _avisar_clic(notification_gateway.notify_whatsapp_click, clic, evento)
    return _respuesta_de_clic(lead_id)


@router.post("/api/v1/events/direct-contact", status_code=200)
async def track_direct_contact(
    request: Request,
    payload: DirectContactPayload,
    repository: LeadRepository = Depends(get_lead_repository),
    notification_gateway: NotificationGateway = Depends(get_notification_gateway),
) -> dict[str, Any]:
    evento = "track_direct_contact"
    logger.info("[%s] Recibiendo evento contacto directo (%s)", evento, payload.action)
    clic: dict[str, Any] = {
        "action": payload.action,
        "target_value": payload.targetValue or config.NOTIFICATION_EMAIL,
        "page_location": payload.pageLocation or request.headers.get("referer", "No especificada"),
        "traffic_source": payload.trafficSource or "Directo / Desconocido",
        "element": payload.element or "Enlace Directo",
        "cookie_consent": payload.cookieConsent,
        "user_agent": request.headers.get("user-agent", "No especificado"),
        **_atribucion(payload),
    }
    if _is_cta_click_duplicate(clic["page_location"], clic["element"], clic["user_agent"], _client_ip(request)):
        logger.info("[%s] Clic duplicado descartado (dedupe)", evento)
        return {"status": "ok", "tracked": True, "duplicate": True}

    lead_id = await _persistir_clic(repository, lambda: _lead_de_contacto_directo(payload, clic), evento)
    await _avisar_clic(notification_gateway.notify_direct_contact, clic, evento)
    return _respuesta_de_clic(lead_id)
