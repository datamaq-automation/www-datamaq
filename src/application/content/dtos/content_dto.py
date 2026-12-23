"""src/application/content/dtos/content_dto.py — DTOs del contenido general; reexporta los de cada contexto."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from pydantic import BaseModel, Field

from src.application.content.dtos.editorial_dto import (
    CAMPOS_SERIE,
    MARCADOR_PENDIENTE,
    CasesFormModel,
    CasesHeroModel,
    CasoFotoModel,
    CasoModel,
    CasosContainerModel,
    GuiaFormularioModel,
    GuiaModel,
    GuiasContainerModel,
    GuiasHeroModel,
    campos_con_marcador,
)
from src.application.leads.dtos.lead_dto import ContactModel
from src.application.lms.dtos.course_dto import CoursesHeroModel
from src.application.seo.dtos.landing_dto import (
    FaqItemModel,
    LandingBenefitModel,
    LandingCampaignModel,
    LandingCampaignsContainerModel,
    LandingFormModel,
    LandingPillModel,
    LandingProofItemModel,
)
from src.application.seo.dtos.seo_dto import IndustriaModel, SeoModel

__all__ = [
    "AboutModel",
    "AssistanceModeModel",
    "BenefitModel",
    "BrandModel",
    "CAMPOS_SERIE",
    "CasesFormModel",
    "CasesHeroModel",
    "CasoFotoModel",
    "CasoModel",
    "CasosContainerModel",
    "ContenidoModel",
    "ContentModel",
    "CookieBannerModel",
    "CoursesHeroModel",
    "CtaModel",
    "FaqItemModel",
    "FaqModel",
    "FooterGroupModel",
    "FooterLinkModel",
    "FooterModel",
    "GuiaFormularioModel",
    "GuiaModel",
    "GuiasContainerModel",
    "GuiasHeroModel",
    "HeroModel",
    "IndustriaModel",
    "LandingBenefitModel",
    "LandingCampaignModel",
    "LandingCampaignsContainerModel",
    "LandingFormModel",
    "LandingPillModel",
    "LandingProofItemModel",
    "LegalModel",
    "LegalPageModel",
    "LegalPagesModel",
    "LegalSectionModel",
    "MARCADOR_PENDIENTE",
    "NavbarLinkModel",
    "NavbarModel",
    "PhotoModel",
    "PlanesModel",
    "PricingModel",
    "ProcessModel",
    "ProcessStepModel",
    "ProfileModel",
    "ProofStripItemModel",
    "ProofStripModel",
    "ServiceCardModel",
    "ServicesModel",
    "ServicioFocoModel",
    "TechnicianModel",
    "TelemetryPlanModel",
    "campos_con_marcador",
]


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


class OtrosTrabajosModel(BaseModel):
    """Trabajos que DataMaq no hace y deriva a un profesional de confianza."""

    etiqueta: str
    titulo: str
    texto: str
    enlaces: list[NavbarLinkModel]


class ServicesModel(BaseModel):
    eyebrow: str = "Servicios"
    title: str
    description: str | None = None
    cta: str | None = None
    cards: list[ServiceCardModel]
    otros: OtrosTrabajosModel | None = None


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
