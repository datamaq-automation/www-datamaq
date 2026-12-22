"""src/application/seo/dtos/seo_dto.py — DTOs de Pydantic para el subdominio de SEO y contenido geolocalizado."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from pydantic import AwareDatetime, BaseModel, Field, model_validator


class SeoModel(BaseModel):
    title: str
    cta: str | None = None
    description: str
    canonical_url: str
    site_name: str
    og_image: str


class LandingFaqItemModel(BaseModel):
    """Equivalente a FaqItemModel, replicado acá porque content_dto ya importa
    de este módulo y la dirección inversa sería un import circular."""

    question: str
    answer: str
    link_label: str | None = None
    """Fragmento de `answer` que se muestra como enlace a `link_url` (el texto de la respuesta no cambia)."""
    link_url: str | None = None


class LandingLinkModel(BaseModel):
    """Enlace interno curado (guía o caso) con anchor text propio de la página."""

    label: str
    url: str


class LandingBloqueModel(BaseModel):
    """Un bloque con título y texto propio (un servicio o un proceso de una industria)."""

    title: str
    text: str


class LandingFormTextoModel(BaseModel):
    """Textos del formulario de evaluación inicial propios de una industria.

    Lo que no se define cae en el texto general del formulario (single_step_contact_form.html).
    El valor elegido en `maquinas` viaja dentro del comentario del lead (FormManager.js), sin
    validación de valores en el servidor.
    """

    subtitle: str | None = None
    empresa_placeholder: str | None = None
    maquinas_label: str | None = None
    maquinas: list[str] = Field(default_factory=list[str])
    comentario_label: str | None = None
    comentario_placeholder: str | None = None


class LandingContentItemModel(BaseModel):
    title: str | None = None
    paragraphs: list[str] = Field(default_factory=list)
    bullets: list[str] = Field(default_factory=list)
    links: list[LandingLinkModel] = Field(default_factory=list[LandingLinkModel])
    # FAQ propia de la localidad o industria. Si viene vacía, la página cae en
    # el FAQ genérico de home_sections.yaml.
    faq: list[LandingFaqItemModel] = Field(default_factory=list[LandingFaqItemModel])
    # Páginas de industria del foco comercial: si `servicios` viene con datos, la página
    # se arma con estas secciones propias (templates/sitio/seo/industria_foco.html) y no con
    # el bloque común de la home.
    badge: str | None = None
    form: LandingFormTextoModel | None = None
    servicios_titulo: str | None = None
    servicios: list[LandingBloqueModel] = Field(default_factory=list[LandingBloqueModel])
    procesos_titulo: str | None = None
    procesos: list[LandingBloqueModel] = Field(default_factory=list[LandingBloqueModel])


class LandingContentModel(BaseModel):
    industrias: dict[str, LandingContentItemModel] = Field(default_factory=dict)
    localidades: dict[str, dict[str, dict[str, LandingContentItemModel]]] = Field(default_factory=dict)


class PlantillaGeoModel(BaseModel):
    """Textos de una página generada (provincia, municipio, localidad o industria).

    Son plantillas `str.format` con los campos {marca}, {provincia}, {municipio},
    {localidad} e {industria}.
    """

    title: str
    description: str
    encabezado: str
    bajada: str
    title_por_slug: dict[str, str] = Field(default_factory=dict)
    """Title específico para un slug (p. ej. una industria cuyo nombre no encaja en la plantilla)."""
    encabezado_por_slug: dict[str, str] = Field(default_factory=dict)
    """H1 específico para un slug (p. ej. las industrias del foco comercial)."""
    bajada_por_slug: dict[str, str] = Field(default_factory=dict)
    """Bajada específica para un slug (p. ej. distritos de cooperativas o marco provincial OCEBA)."""
    description_por_slug: dict[str, str] = Field(default_factory=dict)
    """Meta description específica para un slug."""


class PlantillasGeoModel(BaseModel):
    """Contenido de data/seo/plantillas_geo.yaml."""

    provincia: PlantillaGeoModel
    municipio: PlantillaGeoModel
    localidad: PlantillaGeoModel
    industria: PlantillaGeoModel


class GrupoRobotsModel(BaseModel):
    """Un grupo de robots.txt: user-agents que comparten reglas."""

    nombre: str
    user_agents: list[str] = Field(min_length=1)
    disallow: list[str] = Field(default_factory=list)


class RobotsModel(BaseModel):
    """Contenido de data/config/robots.yaml (política de crawlers, D21)."""

    disallow_comun: list[str] = Field(default_factory=list)
    grupos: list[GrupoRobotsModel] = Field(min_length=1)

    @model_validator(mode="after")
    def validar_un_grupo_por_user_agent(self) -> "RobotsModel":
        vistos: set[str] = set()
        for grupo in self.grupos:
            for agente in grupo.user_agents:
                clave = agente.lower()
                if clave in vistos:
                    raise ValueError(f"El user-agent {agente!r} aparece en más de un grupo")
                vistos.add(clave)
        return self


class SecurityTxtModel(BaseModel):
    """Contenido de data/config/security_txt.yaml (RFC 9116, issue #100)."""

    contact: list[str] = Field(min_length=1)
    expires: AwareDatetime
    preferred_languages: list[str] = Field(default_factory=list)


class CommitIgnoradoModel(BaseModel):
    """Commit de data/ que no cuenta para el lastmod del sitemap."""

    hash: str = Field(pattern=r"^[0-9a-f]{40}$")
    motivo: str = Field(min_length=1)


class SitemapLastmodModel(BaseModel):
    """Contenido de data/config/sitemap_lastmod.yaml (issue #107)."""

    commits_ignorados: list[CommitIgnoradoModel] = []


class TarjetaOgModel(BaseModel):
    """Imagen para compartir propia de una página (data/config/og_cards.yaml)."""

    imagen: str
    etiqueta: str
    titulo: str


class TarjetasOgModel(BaseModel):
    marca: str
    tarjetas: dict[str, TarjetaOgModel] = Field(default_factory=dict[str, TarjetaOgModel])


class IndexNowModel(BaseModel):
    """Contenido de data/config/indexnow.yaml: clave pública del protocolo IndexNow (issue #261)."""

    key: str = Field(pattern=r"^[0-9a-f]{32}$")


class IndustriaModel(BaseModel):
    industrias: dict[str, str]
