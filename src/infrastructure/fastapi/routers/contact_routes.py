"""src/infrastructure/fastapi/routers/contact_routes.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from datetime import datetime
from hashlib import sha256
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse

from src.adapters.contenido.presentador import present_contenido
from src.adapters.seo.presentador import resolver_titulo_y_descripcion
from src.application.content.content_dto import ContenidoModel
from src.application.leads.lead_dto import (
    ContactSubmitPayload,
    DirectContactPayload,
    WhatsAppClickPayload,
)
from src.application.leads.notification_gateway import NotificationGateway
from src.application.leads.use_cases.submit_lead import SubmitLeadInput
from src.domain.leads.entities import Lead
from src.domain.leads.repositories import LeadRepository
from src.domain.leads.value_objects import ContactInfo, LeadSubmissionResult
from src.infrastructure.composicion.leads import crear_submit_lead
from src.infrastructure.external.turnstile_verifier import verificar_token
from src.infrastructure.fastapi.dependencies import (
    get_contenido,
    get_lead_repository,
    get_notification_gateway,
    templates,
)
from src.infrastructure.fastapi.metrics import registry
from src.infrastructure.fastapi.middleware import get_client_ip
from src.infrastructure.fastapi.utils.seo import canonical_url
from src.infrastructure.settings import config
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
    now = datetime.utcnow()

    # Limpiar entradas antiguas
    expired_keys = [k for k, t in _cta_click_dedup_cache.items() if (now - t).total_seconds() > _DEDUP_WINDOW_SECONDS]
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
async def contact_page(request: Request, contenido: ContenidoModel = Depends(get_contenido)):
    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    content_data = presented["content"]
    contact_data = content_data["contact"]

    base_seo: dict[str, Any] = presented["seo"]
    titulo_seo, descripcion_seo = resolver_titulo_y_descripcion(
        titulo=contact_data["title"],
        descripcion=contact_data["subtitle"],
        marca=brand_data["brandName"],
        seo_title=contact_data.get("seo_title"),
        meta_description=contact_data.get("meta_description"),
    )
    seo: dict[str, Any] = {
        **base_seo,
        "title": titulo_seo,
        "description": descripcion_seo,
        "canonical_url": canonical_url(request.url),
        "og_image_width": 1200,
        "og_image_height": 630,
    }
    context: dict[str, Any] = {
        "brand": brand_data,
        "content": content_data,
        "seo": seo,
        "footer": presented.get("footer"),
        "contact_hero": {
            "title": f"{contact_data['title']} con {brand_data['brandName']}",
            "subtitle": contact_data["subtitle"],
        },
    }
    return templates.TemplateResponse(request=request, name="contact.html", context=context)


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
        captcha_token=payload.captchaToken,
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
    use_case = crear_submit_lead(repository, notification_gateway)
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
        logger.warning("[submit_contact] Anti-bot inválido (ip=%s, request_id=%s)", client_ip, request_id)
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


@router.post("/api/v1/events/whatsapp-click", status_code=200)
async def track_whatsapp_click(
    request: Request,
    payload: WhatsAppClickPayload | None = None,
    repository: LeadRepository = Depends(get_lead_repository),
    notification_gateway: NotificationGateway = Depends(get_notification_gateway),
) -> dict[str, Any]:
    logger.info("[track_whatsapp_click] Recibiendo evento click en WhatsApp")
    page_url = (payload and payload.pageLocation) or request.headers.get("referer", "No especificada")
    traffic = (payload and payload.trafficSource) or "Botón WhatsApp CTA"
    element = (payload and payload.element) or "Botón Flotante (FAB)"
    user_agent = request.headers.get("user-agent", "No especificado")
    cookie_consent = payload.cookieConsent if payload else None

    # 0. Dedupe de clics: evitar duplicados dentro de 60 segundos
    if _is_cta_click_duplicate(page_url, element, user_agent, _client_ip(request)):
        logger.info("[track_whatsapp_click] Clic duplicado descartado (dedupe)")
        return {"status": "ok", "tracked": True, "duplicate": True}

    # 1. Persistir el evento de clic en la base de datos de leads
    lead_id: str | None = None
    try:
        landing_slug = payload.landingSlug if payload else None
        cta_element = payload.ctaElement if payload else None

        lead = Lead.create(
            contact=ContactInfo(
                name=f"⚡ Clic en {element}",
                email=None,
                phone=None,
                company=None,
            ),
            comment=f"Usuario hizo clic en {element} desde la página: {page_url}",
            preferred_contact_channel="whatsapp",
            page_location=page_url,
            traffic_source=traffic,
            user_agent=user_agent,
            gclid=payload.gclid if payload else None,
            gbraid=payload.gbraid if payload else None,
            wbraid=payload.wbraid if payload else None,
            utm_source=payload.utmSource if payload else None,
            utm_medium=payload.utmMedium if payload else None,
            utm_campaign=payload.utmCampaign if payload else None,
            lead_source="whatsapp_cta",
            raw_referrer=payload.rawReferrer if payload else None,
            landing_slug=landing_slug,
            cta_element=cta_element,
        )
        await repository.save(lead)
        lead_id = f"lead_{lead.id}"
        logger.info("[track_whatsapp_click] Clic WhatsApp persistido: lead_id=%s", lead_id)
        registry.cta_clicks_total.inc()
    except Exception as e:
        logger.error("[track_whatsapp_click] Error al persistir clic WhatsApp: error_type=%s", type(e).__name__)  # noqa: TRY400  # sin traceback: el mensaje del driver puede traer PII

    # 2. Notificación instantánea a Telegram (formato conciso para eventos)
    click_data: dict[str, Any] = {
        "page_location": page_url,
        "traffic_source": traffic,
        "element": element,
        "cookie_consent": cookie_consent,
        "user_agent": user_agent,
        "utm_source": payload.utmSource if payload else None,
        "utm_medium": payload.utmMedium if payload else None,
        "utm_campaign": payload.utmCampaign if payload else None,
        "gclid": payload.gclid if payload else None,
        "gbraid": payload.gbraid if payload else None,
        "wbraid": payload.wbraid if payload else None,
        # El referrer crudo ya se persiste con el lead; sin esta clave nunca llegaba
        # a Telegram y todo clic sin UTM se reportaba como "Tráfico Directo".
        "raw_referrer": payload.rawReferrer if payload else None,
    }

    try:
        await notification_gateway.notify_whatsapp_click(click_data)
    except Exception as e:
        logger.warning("[track_whatsapp_click] Error no bloqueante al notificar evento WhatsApp: %s", e)

    response_data: dict[str, Any] = {"status": "ok", "tracked": True}
    if lead_id:
        response_data["leadId"] = lead_id
    return response_data


@router.post("/api/v1/events/direct-contact", status_code=200)
async def track_direct_contact(
    request: Request,
    payload: DirectContactPayload,
    repository: LeadRepository = Depends(get_lead_repository),
    notification_gateway: NotificationGateway = Depends(get_notification_gateway),
) -> dict[str, Any]:
    logger.info("[track_direct_contact] Recibiendo evento contacto directo (%s)", payload.action)
    page_url = payload.pageLocation or request.headers.get("referer", "No especificada")
    traffic = payload.trafficSource or "Directo / Desconocido"
    element = payload.element or "Enlace Directo"
    target_value = payload.targetValue or config.NOTIFICATION_EMAIL
    user_agent = request.headers.get("user-agent", "No especificado")
    cookie_consent = payload.cookieConsent

    # 0. Dedupe de clics: evitar duplicados dentro de 60 segundos
    if _is_cta_click_duplicate(page_url, element, user_agent, _client_ip(request)):
        logger.info("[track_direct_contact] Clic duplicado descartado (dedupe)")
        return {"status": "ok", "tracked": True, "duplicate": True}

    # 1. Persistir el evento en la base de datos de leads
    lead_id: str | None = None
    action_desc = {
        "email_click": f"Clic en Email mailto ({target_value})",
        "email_copy": f"Copia de Email al portapapeles ({target_value})",
        "phone_click": f"Clic en Teléfono tel ({target_value})",
        "phone_copy": f"Copia de Teléfono al portapapeles ({target_value})",
    }.get(payload.action, f"Interacción directa ({payload.action}) con {target_value}")

    pref_channel = "email" if "email" in payload.action else "phone"

    try:
        landing_slug = payload.landingSlug
        cta_element = payload.ctaElement

        lead = Lead.create(
            contact=ContactInfo(
                name=f"⚡ {action_desc}",
                email=target_value if "email" in payload.action else None,
                phone=target_value if "phone" in payload.action else None,
                company=None,
            ),
            comment=f"Usuario interactuó con datos de contacto ({action_desc}) desde la página: {page_url}",
            preferred_contact_channel=pref_channel,
            page_location=page_url,
            traffic_source=traffic,
            user_agent=user_agent,
            gclid=payload.gclid,
            gbraid=payload.gbraid,
            wbraid=payload.wbraid,
            utm_source=payload.utmSource,
            utm_medium=payload.utmMedium,
            utm_campaign=payload.utmCampaign,
            lead_source=f"direct_contact_{payload.action}",
            raw_referrer=payload.rawReferrer,
            landing_slug=landing_slug,
            cta_element=cta_element,
        )
        await repository.save(lead)
        lead_id = f"lead_{lead.id}"
        logger.info("[track_direct_contact] Evento contacto directo persistido: lead_id=%s", lead_id)
        registry.cta_clicks_total.inc()
    except Exception as e:
        logger.error("[track_direct_contact] Error al persistir contacto directo: error_type=%s", type(e).__name__)  # noqa: TRY400  # sin traceback: el mensaje del driver puede traer PII

    # 2. Notificación instantánea a Telegram
    contact_data: dict[str, Any] = {
        "action": payload.action,
        "target_value": target_value,
        "page_location": page_url,
        "traffic_source": traffic,
        "element": element,
        "cookie_consent": cookie_consent,
        "user_agent": user_agent,
        "utm_source": payload.utmSource,
        "utm_medium": payload.utmMedium,
        "utm_campaign": payload.utmCampaign,
        "gclid": payload.gclid,
        "gbraid": payload.gbraid,
        "wbraid": payload.wbraid,
        "raw_referrer": payload.rawReferrer,
    }

    try:
        await notification_gateway.notify_direct_contact(contact_data)
    except Exception as e:
        logger.warning("[track_direct_contact] Error no bloqueante al notificar contacto directo: %s", e)

    response_data: dict[str, Any] = {"status": "ok", "tracked": True}
    if lead_id:
        response_data["leadId"] = lead_id
    return response_data
