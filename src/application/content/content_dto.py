"""src/application/content/content_dto.py — DTOs de Pydantic para el subdominio de contenido general, servicios, planes y layout."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re
from typing import Literal, cast

from pydantic import BaseModel, Field, model_validator

from src.application.leads.lead_dto import ContactModel
from src.application.seo.seo_dto import LandingFormTextoModel, LandingLinkModel, SeoModel


class PhotoModel(BaseModel):
    src: str
    alt: str
    width: int | None = None
    height: int | None = None


class TechnicianModel(BaseModel):
    name: str
    role: str
    photo: PhotoModel
    linkedin_url: str | None = None
    bio: str | None = None


class CtaModel(BaseModel):
    label: str
    href: str


class BenefitModel(BaseModel):
    title: str
    cta: str | None = None
    text: str


class NavbarLinkModel(BaseModel):
    label: str
    href: str


class FaqItemModel(BaseModel):
    question: str
    answer: str


class ServicioFocoModel(BaseModel):
    """Servicio del foco comercial, declarado primero en el JSON-LD de la organización."""

    name: str
    description: str


class BrandModel(BaseModel):
    brandName: str
    brandAriaLabel: str
    baseOperativa: str
    contactEmail: str
    whatsappUrl: str | None = None
    technician: TechnicianModel
    footerDescription: str
    address: dict[str, str] | None = None
    geo: dict[str, float] | None = None
    openingHours: str | None = None
    sameAs: list[str] | None = None
    temasFoco: list[str] = Field(default_factory=list[str])
    servicioFoco: ServicioFocoModel | None = None


class HeroModel(BaseModel):
    badge: str
    title: str
    subtitle: str
    responseNote: str
    primaryCta: CtaModel
    secondaryCta: CtaModel
    benefits: list[BenefitModel]
    image: PhotoModel


class ServiceCardModel(BaseModel):
    id: str
    title: str
    cta: str | None = None
    description: str
    problem: str
    key_points: list[str]
    proof: str | None = None
    caso_slug: str | None = None
    modality: str | None = "both"
    cta_href: str | None = None


class ServicesModel(BaseModel):
    eyebrow: str = "Servicios"
    title: str
    description: str | None = None
    cta: str | None = None
    cards: list[ServiceCardModel]


class NavbarModel(BaseModel):
    links: list[NavbarLinkModel]


class FaqModel(BaseModel):
    eyebrow: str = "Ayuda"
    title: str = "Preguntas frecuentes"
    questions: list[FaqItemModel]


class AboutModel(BaseModel):
    title: str
    cta: str | None = None
    paragraphs: list[str]
    image: PhotoModel


class ProfileModel(BaseModel):
    eyebrow: str | None = None
    title: str | None = None
    description: str | None = None
    detail_label: str | None = None
    detail_copy: str | None = None
    bullets: list[str]
    cta_label: str | None = None
    cta_href: str | None = None


class ProofStripItemModel(BaseModel):
    label: str | None = None
    text: str


class ProofStripModel(BaseModel):
    items: list[ProofStripItemModel]


class ProcessStepModel(BaseModel):
    title: str
    text: str


class ProcessModel(BaseModel):
    eyebrow: str
    title: str
    description: str | None = None
    steps: list[ProcessStepModel]


class LegalModel(BaseModel):
    text: str


class TelemetryPlanModel(BaseModel):
    id: str
    name: str
    badge: str | None = None
    price: str
    tagline: str
    featured: bool = False
    features: list[str]
    cta_label: str
    cta_whatsapp_text: str


class PlanesModel(BaseModel):
    eyebrow: str = "Planes de Telemetría"
    title: str
    subtitle: str
    note: str | None = None
    plans: list[TelemetryPlanModel]


class PricingModel(BaseModel):
    eyebrow: str = "Planes y Precios"
    title: str
    subtitle: str
    seo_title: str
    seo_description: str
    note: str | None = None


class CookieBannerModel(BaseModel):
    title: str
    text: str
    accept_label: str
    reject_label: str
    more_info_label: str
    more_info_link: str


class LegalSectionModel(BaseModel):
    title: str
    paragraphs: list[str]


class LegalPageModel(BaseModel):
    title: str
    last_updated: str
    introduction: str
    sections: list[LegalSectionModel]


class LegalPagesModel(BaseModel):
    terms: LegalPageModel
    privacy: LegalPageModel | None = None


class AssistanceModeModel(BaseModel):
    label: str
    description: str
    icon: str


class CoursesHeroModel(BaseModel):
    badge: str
    title: str
    subtitle: str
    assistance_cta_label: str
    assistance_cta_href: str
    seo_title: str | None = None
    """Title SEO completo (se usa tal cual). Si falta, se arma con el título + marca."""
    meta_description: str | None = None
    """Meta description SEO. Si falta, se usa el subtítulo o la descripción visible."""


class CasesFormModel(LandingFormTextoModel):
    """Textos del formulario de consulta del detalle de un caso."""

    title: str
    badge: str
    cta_button: str


class CasesHeroModel(BaseModel):
    badge: str
    title: str
    subtitle: str
    detail_sidebar_title: str = "¿Tenés un caso similar?"
    detail_sidebar_text: str = ""
    detail_sidebar_cta: str = "Contactar"
    formulario: CasesFormModel | None = None
    """Sin él, el detalle de caso no muestra formulario."""
    serie_labels: dict[str, str] = Field(default_factory=dict[str, str])


class GuiasHeroModel(BaseModel):
    badge: str = "Base de Conocimiento y Guías Técnicas"
    title: str = "Guías de Ingeniería de Datos y Eficiencia Energética"
    subtitle: str = "Artículos técnicos, marcos regulatorios y procedimientos prácticos de telemetría IoT y optimización energética."
    detail_sidebar_title: str = "¿Necesitás aplicar esto en tu planta?"
    detail_sidebar_text: str = (
        "Coordinamos un relevamiento técnico en campo para diagnosticar tu tablero y medir tu consumo real."
    )
    detail_sidebar_cta: str = "Consultar por WhatsApp"


class ContentModel(BaseModel):
    hero: HeroModel
    proof_strip: ProofStripModel
    services: ServicesModel
    planes: PlanesModel | None = None
    pricing: PricingModel | None = None
    navbar: NavbarModel
    faq: FaqModel
    about: AboutModel
    profile: ProfileModel
    legal: LegalModel
    contact: ContactModel
    cookie_banner: CookieBannerModel
    assistance_modes: dict[str, AssistanceModeModel]
    courses: CoursesHeroModel
    cases: CasesHeroModel
    guias: GuiasHeroModel | None = None
    process: ProcessModel


class FooterLinkModel(BaseModel):
    label: str
    href: str


class FooterGroupModel(BaseModel):
    title: str
    links: list[FooterLinkModel]


class FooterModel(BaseModel):
    navigation_groups: list[FooterGroupModel]
    cta_title: str
    cta_label: str
    whatsapp_text: str | None = None
    terms_label: str
    terms_href: str
    privacy_label: str | None = None
    privacy_href: str | None = None
    copyright_suffix: str
    source_code_label: str = "Código fuente (AGPL-3.0)"
    source_code_href: str = ""


class ContenidoModel(BaseModel):
    brand: BrandModel
    content: ContentModel
    seo: SeoModel
    legal_pages: LegalPagesModel
    footer: FooterModel


class IndustriaModel(BaseModel):
    industrias: dict[str, str]


class CasoFotoModel(BaseModel):
    src: str = Field(..., pattern=r"^/static/.+")
    alt: str = Field(..., min_length=1)


# Campos que todo caso de la serie tiene que traer completos (datamaq#264).
CAMPOS_SERIE = ("industria", "equipo_reemplazado", "sintoma", "decision", "montaje", "puesta_en_marcha", "resultado")


# Marcadores que deja un borrador donde falta un dato. TODO solo en mayúsculas y como palabra entera.
MARCADOR_PENDIENTE = re.compile(r"\[(?:DATO DEL DUEÑO|POR CONFIRMAR|CONFIRMAR)[^\]]*\]|\bTODO\b")


def campos_con_marcador(valor: object, campo: str = "") -> list[str]:
    """Rutas (p. ej. `fotos.0.alt`) de los textos que todavía tienen un marcador pendiente."""
    if isinstance(valor, str):
        return [campo] if MARCADOR_PENDIENTE.search(valor) else []
    if isinstance(valor, dict):
        hijos = list(cast("dict[str, object]", valor).items())
    elif isinstance(valor, list):
        hijos = [(str(i), v) for i, v in enumerate(cast("list[object]", valor))]
    else:
        return []
    return [ruta for clave, v in hijos for ruta in campos_con_marcador(v, f"{campo}.{clave}".lstrip("."))]


class CasoModel(BaseModel):
    """Caso de `data/core/casos/<slug>/caso.yaml`.

    Sin `serie` exige `problem` y `solution`. Con `serie` exige CAMPOS_SERIE y al menos una
    foto: un caso incompleto no valida, en vez de publicarse con huecos.
    """

    # lead_source es `caso_<slug>` y la columna admite 80 caracteres.
    slug: str = Field(..., max_length=75)
    title: str = Field(..., min_length=1)
    industry: str
    location: str
    client: str | None = None
    summary: str
    problem: str | None = None
    solution: str | None = None
    results: list[str] = Field(default_factory=list[str])
    serie: Literal["anatomia-reemplazo"] | None = None
    industria: Literal["grafica", "papelera"] | None = None
    equipo_reemplazado: str | None = None
    sintoma: str | None = None
    decision: str | None = None
    """Por qué se reemplazó en vez de reparar."""
    montaje: str | None = None
    puesta_en_marcha: str | None = None
    resultado: str | None = None
    fotos: list[CasoFotoModel] = Field(default_factory=list[CasoFotoModel])
    published_at: str
    og_image: str | None = None
    content: str | None = None
    seo_title: str | None = None
    """Title SEO completo (se usa tal cual). Si falta, se arma con el título + marca."""
    meta_description: str | None = None
    """Meta description SEO. Si falta, se usa el resumen o el subtítulo."""

    @model_validator(mode="after")
    def exigir_campos(self) -> "CasoModel":
        requeridos = CAMPOS_SERIE if self.serie else ("problem", "solution")
        faltan = [campo for campo in requeridos if not str(getattr(self, campo) or "").strip()]
        if self.serie and not self.fotos:
            faltan.append("fotos")
        if faltan:
            raise ValueError(f"Caso {self.slug}: faltan campos: {', '.join(faltan)}")
        pendientes = campos_con_marcador(self.model_dump())
        if pendientes:
            raise ValueError(f"Caso {self.slug}: datos sin completar en: {', '.join(pendientes)}")
        return self


class CasosContainerModel(BaseModel):
    casos: list[CasoModel]


class GuiaFormularioModel(BaseModel):
    """Formulario de consulta que una guía puede declarar en su guia.yaml (si no lo declara, no se muestra)."""

    title: str
    subtitle: str
    badge: str | None = None
    cta_button: str
    cta_arriba_label: str
    """Texto del botón que, al inicio de la guía, baja hasta el formulario."""
    empresa_placeholder: str | None = None
    opcion_vacia: str = "Elegí una opción"
    distribuidora_label: str
    distribuidoras: list[str]
    tarifa_label: str
    tarifas: list[str]
    comentario_label: str
    comentario_placeholder: str | None = None


class GuiaModel(BaseModel):
    slug: str
    title: str = Field(..., min_length=1)
    category: str
    reading_time: str
    summary: str
    problem: str
    solution: str
    key_takeaways: list[str] = Field(default_factory=list)
    published_at: str
    og_image: str | None = None
    content: str | None = None
    seo_title: str | None = None
    """Title SEO completo (se usa tal cual). Si falta, se arma con el título + marca."""
    meta_description: str | None = None
    """Meta description SEO. Si falta, se usa el resumen o el subtítulo."""
    formulario: GuiaFormularioModel | None = None
    enlaces_relacionados: list[LandingLinkModel] | None = None
    """None: bloque de servicios por defecto. Lista (aun vacía): solo esos enlaces, y sin bloque si está vacía."""


class GuiasContainerModel(BaseModel):
    guias: list[GuiaModel]


class LandingBenefitModel(BaseModel):
    title: str
    text: str


class LandingFormModel(BaseModel):
    title: str
    subtitle: str
    cta_button: str = "Solicitar Diagnóstico Express"
    empresa_placeholder: str | None = None
    maquinas_label: str | None = None
    maquinas: list[str] = Field(default_factory=list[str])
    comentario_label: str | None = None
    comentario_placeholder: str | None = None


class LandingProofItemModel(BaseModel):
    title: str
    description: str


class LandingPillModel(BaseModel):
    """Badge corto de propuesta de valor bajo el hero (icono Bootstrap Icons + texto)."""

    icon: str
    label: str


class LandingCampaignModel(BaseModel):
    slug: str
    badge: str
    hero_title: str
    hero_subtitle: str
    hero_pills: list[LandingPillModel] = Field(default_factory=list[LandingPillModel])
    primary_cta_label: str
    primary_cta_whatsapp_text: str
    secondary_cta_label: str | None = None
    secondary_cta_href: str | None = None
    benefits: list[LandingBenefitModel]
    form: LandingFormModel | None = None
    proof_items: list[LandingProofItemModel] = Field(default_factory=list[LandingProofItemModel])
    faqs: list[FaqItemModel] = Field(default_factory=list[FaqItemModel])
    seo_title: str | None = None
    """Title SEO completo (se usa tal cual). Si falta, se arma con el título + marca."""
    meta_description: str | None = None
    """Meta description SEO. Si falta, se usa el resumen o el subtítulo."""
    related_title: str | None = None
    """Título del bloque de enlaces a páginas relacionadas (p. ej. las industrias del foco)."""
    related_links: list[LandingLinkModel] = Field(default_factory=list[LandingLinkModel])
    procesos: list[LandingLinkModel] = Field(default_factory=list[LandingLinkModel])
    """Máquinas y procesos atendidos: cada uno enlaza a la página de su industria."""
    beneficios_titulo: str | None = None
    """Título de la sección de servicios. Si falta, la sección no se muestra."""
    beneficios_bajada: str | None = None
    """Bajada de la sección de servicios."""
    zona_servida: str | None = None
    """Zona declarada en el JSON-LD del servicio (areaServed)."""


class LandingCampaignsContainerModel(BaseModel):
    calidad_energia: LandingCampaignModel
    telemetria_industrial: LandingCampaignModel
    adquisicion_datos_produccion: LandingCampaignModel | None = None
    planos_electricos: LandingCampaignModel | None = None
    obras_montaje: LandingCampaignModel | None = None
    eficiencia_energetica: LandingCampaignModel | None = None
    electronica_industrial_grafica_papelera: LandingCampaignModel | None = None
    factor_potencia: LandingCampaignModel | None = None
    control_demanda: LandingCampaignModel | None = None
