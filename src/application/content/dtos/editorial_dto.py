"""src/application/content/dtos/editorial_dto.py — DTOs de Pydantic de casos y guías."""

# SPDX-License-Identifier: AGPL-3.0-or-later

import re
from typing import Literal, cast

from pydantic import BaseModel, Field, model_validator

from src.application.seo.dtos.seo_dto import LandingFormTextoModel, LandingLinkModel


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
    campo_distribuidora: Literal["distribuidora", "equipo"] = "distribuidora"
    """Nombre del primer selector. "equipo" viaja solo en el detalle, no en la columna distribuidora."""
    campo_tarifa: Literal["tarifa", "lugar"] = "tarifa"
    distribuidora_label: str
    distribuidoras: list[str]
    tarifa_label: str
    tarifas: list[str]
    comentario_label: str
    comentario_placeholder: str | None = None


class GuiaServicioModel(BaseModel):
    """Servicio que ofrece la guía, para el JSON-LD Service."""

    nombre: str
    zona_servida: str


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
    servicio: GuiaServicioModel | None = None
    enlaces_relacionados: list[LandingLinkModel] | None = None
    """None: bloque de servicios por defecto. Lista (aun vacía): solo esos enlaces, y sin bloque si está vacía."""


class GuiasContainerModel(BaseModel):
    guias: list[GuiaModel]
