"""src/application/seo/dtos/landing_dto.py — DTOs de Pydantic de las campañas de landing."""

# SPDX-License-Identifier: AGPL-3.0-or-later

from typing import Literal

from pydantic import BaseModel, Field

from src.application.seo.dtos.seo_dto import LandingLinkModel


class FaqItemModel(BaseModel):
    question: str
    answer: str


class LandingBenefitModel(BaseModel):
    title: str
    text: str


class LandingOpcionModel(BaseModel):
    valor: str
    etiqueta: str | None = None


class LandingCampoModel(BaseModel):
    """Campo de selección propio de una landing. Lo elegido viaja en el comentario del lead, con su etiqueta."""

    nombre: str
    etiqueta: str
    ayuda: str
    requerido: bool = True
    tipo: Literal["lista", "opciones"] = "lista"
    opciones: list[LandingOpcionModel] = Field(min_length=2)
    elegida: str | None = None


class LandingWhatsappModel(BaseModel):
    """Enlace a WhatsApp debajo del botón, con su evento de medición."""

    texto: str
    landing: str
    evento: str
    evento_etiqueta: str


class FormularioModel(BaseModel):
    """Lo que una página puede cambiar del formulario de una pantalla. Vacío: se usa el texto general."""

    empresa_placeholder: str | None = None
    maquinas_label: str | None = None
    maquinas: list[str] = Field(default_factory=list[str])
    comentario_label: str | None = None
    comentario_placeholder: str | None = None
    badge: str | None = None
    badge_icono: str | None = None
    nombre_placeholder: str | None = None
    empresa_requerida: bool = False
    campos: list[LandingCampoModel] = Field(default_factory=list[LandingCampoModel])
    opcion_vacia: str = "Elegí una opción"
    con_comentario: bool = True
    ocultos: dict[str, str] = Field(default_factory=dict[str, str])
    whatsapp: LandingWhatsappModel | None = None
    nota: str | None = None
    distribuidoras: list[str] = Field(default_factory=list[str])
    """Selectores de distribuidora y tarifa (GuiaFormularioModel)."""


class LandingFormModel(FormularioModel):
    title: str
    subtitle: str
    cta_button: str = "Solicitar Diagnóstico Express"


class LandingProofItemModel(BaseModel):
    title: str
    description: str


class LandingPillModel(BaseModel):
    """Badge corto de propuesta de valor bajo el hero (icono Bootstrap Icons + texto)."""

    icon: str
    label: str


class LandingAliadosModel(BaseModel):
    """Bloque para quien contrata el trabajo para un cliente suyo (consultores, vendedores de equipos)."""

    titulo: str
    texto: str
    boton: str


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
    aliados: LandingAliadosModel | None = None
    """Si falta, el bloque no se muestra."""
    pasos_titulo: str | None = None
    """Título de la sección de pasos del trabajo. Si falta, la sección no se muestra."""
    pasos: list[LandingBenefitModel] = Field(default_factory=list[LandingBenefitModel])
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
    instalacion_powermeter: LandingCampaignModel | None = None
