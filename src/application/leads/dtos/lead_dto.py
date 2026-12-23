"""src/application/leads/dtos/lead_dto.py — DTOs de Pydantic para el subdominio de leads y contacto."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from pydantic import BaseModel, EmailStr, Field, model_validator

from src.domain.leads.value_objects import tiene_medio_de_contacto


class OptionModel(BaseModel):
    value: str
    label: str


class FieldModel(BaseModel):
    id: str
    label: str
    autocomplete: str | None = None
    type: str | None = "text"  # "text", "textarea", "select"
    options: list[OptionModel] | None = None
    helper: str | None = None
    """Ayuda del campo. Si falta, se muestra el texto general (`optional_text`)."""


class StepModel(BaseModel):
    title: str
    cta: str | None = None
    fields: list[FieldModel]


class AltEmailModel(BaseModel):
    label: str
    title: str
    cta: str | None = None
    email: str


class ContactModel(BaseModel):
    title: str
    subtitle: str
    cta: str
    alt_email: AltEmailModel
    progress_text: str
    privacy_note: str
    error_message: str
    optional_text: str
    steps: list[StepModel]
    seo_title: str | None = None
    """Title SEO completo (se usa tal cual). Si falta, se arma con el título + marca."""
    meta_description: str | None = None
    """Meta description SEO. Si falta, se usa el subtítulo o la descripción visible."""


class ContactSubmitPayload(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    firstName: str | None = Field(None, max_length=60)
    lastName: str | None = Field(None, max_length=60)
    email: EmailStr | None = None
    phone: str | None = Field(None, max_length=30)
    company: str | None = Field(None, max_length=120)
    geographicLocation: str | None = Field(None, max_length=200)
    comment: str = Field(..., min_length=1, max_length=3000)
    preferredContactChannel: str | None = "whatsapp"
    pageLocation: str | None = Field(None, max_length=500)
    trafficSource: str | None = Field(None, max_length=500)
    gclid: str | None = Field(None, max_length=255)
    # gbraid y wbraid (iOS, sin cookies de terceros) van separados del gclid: Google Ads
    # los importa en columnas distintas en las conversiones offline (#115).
    gbraid: str | None = Field(None, max_length=255)
    wbraid: str | None = Field(None, max_length=255)
    fbclid: str | None = Field(None, max_length=255)
    utmSource: str | None = Field(None, max_length=255)
    utmMedium: str | None = Field(None, max_length=255)
    utmCampaign: str | None = Field(None, max_length=255)
    userAgent: str | None = Field(None, max_length=500)
    createdAt: str | None = None  # Ignorado: el servidor genera el timestamp
    captchaToken: str | None = None
    leadSource: str | None = Field(None, max_length=80)
    # Decisión del banner de cookies; sin "accepted" no se envía nada a GA4 desde el servidor.
    cookieConsent: str | None = Field(None, max_length=50)
    website_url_hp: str | None = Field(None, max_length=120)  # Campo Honeypot anti-spam
    empresa_verificacion: str | None = None  # Campo Honeypot señuelo adicional (Issue #38)
    distribuidora: str | None = Field(None, max_length=60)
    potencia_kw: str | None = Field(None, max_length=40)
    potenciaKw: str | None = Field(None, max_length=40)
    servicio_interes: str | None = Field(None, max_length=120)
    servicioInteres: str | None = Field(None, max_length=120)
    utm_term: str | None = Field(None, max_length=255)
    utmTerm: str | None = Field(None, max_length=255)
    utm_content: str | None = Field(None, max_length=255)
    utmContent: str | None = Field(None, max_length=255)
    # Calificación determinística del chatbot (#185): "descartado" evita alertas y outbox.
    qualificationStatus: str | None = Field(None, max_length=20)
    rejectionReason: str | None = Field(None, max_length=200)
    # Clave de envío (UUID v4) generada una vez por el formulario y reutilizada en reintentos.
    # Opcional: sin ella se usa el respaldo por correo y teléfono (ventana de 10 min).
    submissionKey: str | None = Field(
        None,
        min_length=36,
        max_length=36,
        pattern=r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-4[0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}$",
    )

    @model_validator(mode="after")
    def exigir_medio_de_contacto(self) -> "ContactSubmitPayload":
        """También del lado del servidor: la validación del navegador se puede saltear."""
        es_descarte = self.qualificationStatus == "descartado"  # estadística del chatbot, no espera respuesta
        es_senuelo = bool((self.website_url_hp or "").strip() or (self.empresa_verificacion or "").strip())
        if not (es_descarte or es_senuelo or tiene_medio_de_contacto(self.email, self.phone)):
            raise ValueError("Falta un medio de contacto: email o teléfono.")
        return self


class WhatsAppClickPayload(BaseModel):
    pageLocation: str | None = Field(None, max_length=500)
    trafficSource: str | None = Field(None, max_length=500)
    element: str | None = Field(None, max_length=200)
    cookieConsent: str | None = Field(None, max_length=50)
    utmSource: str | None = Field(None, max_length=255)
    utmMedium: str | None = Field(None, max_length=255)
    utmCampaign: str | None = Field(None, max_length=255)
    gclid: str | None = Field(None, max_length=255)
    # gbraid y wbraid (iOS, sin cookies de terceros) van separados del gclid: Google Ads
    # los importa en columnas distintas en las conversiones offline (#115).
    gbraid: str | None = Field(None, max_length=255)
    wbraid: str | None = Field(None, max_length=255)
    rawReferrer: str | None = Field(None, max_length=500)
    landingSlug: str | None = Field(None, max_length=100)
    ctaElement: str | None = Field(None, max_length=200)


class DirectContactPayload(BaseModel):
    action: str = Field(..., max_length=50)  # 'email_click', 'email_copy', 'phone_click', 'phone_copy'
    targetValue: str | None = Field(None, max_length=120)  # e.g. 'info@datamaq.com.ar', '+54 11 5629 7160'
    pageLocation: str | None = Field(None, max_length=500)
    trafficSource: str | None = Field(None, max_length=500)
    element: str | None = Field(None, max_length=200)
    cookieConsent: str | None = Field(None, max_length=50)
    utmSource: str | None = Field(None, max_length=255)
    utmMedium: str | None = Field(None, max_length=255)
    utmCampaign: str | None = Field(None, max_length=255)
    gclid: str | None = Field(None, max_length=255)
    # gbraid y wbraid (iOS, sin cookies de terceros) van separados del gclid: Google Ads
    # los importa en columnas distintas en las conversiones offline (#115).
    gbraid: str | None = Field(None, max_length=255)
    wbraid: str | None = Field(None, max_length=255)
    rawReferrer: str | None = Field(None, max_length=500)
    landingSlug: str | None = Field(None, max_length=100)
    ctaElement: str | None = Field(None, max_length=200)
