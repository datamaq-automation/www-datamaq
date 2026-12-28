"""src/application/content/use_cases/data_service.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from typing import Any

from src.application.content.dtos.content_dto import (
    ContenidoModel,
    IndustriaModel,
    LandingCampaignModel,
    LandingCampaignsContainerModel,
    TelemetryPlanModel,
)
from src.application.content.use_cases.editorial_loader import EditorialLoader
from src.application.lms.use_cases.lms_loader import LmsLoader
from src.application.seo.use_cases.seo_loader import SeoLoader
from src.domain.content.ports import DatosGateway, HtmlGateway

_NAVEGACION_POR_DEFECTO: dict[str, Any] = {
    "title": "Navegación",
    "links": [
        {"label": "Inicio", "href": "/"},
        {"label": "Casos", "href": "/casos"},
        {"label": "Cursos", "href": "/cursos"},
        {"label": "Contacto", "href": "/contact"},
    ],
}


class DataService(SeoLoader, LmsLoader, EditorialLoader):
    """Contenido del sitio. SEO, cursos, casos y guías se heredan de su cargador."""

    def get_canal_contacto(self) -> dict[str, Any]:
        """Textos y mapa de líneas para los botones de contacto (data/config/canal_contacto.yaml)."""
        return self.datos.leer("config/canal_contacto.yaml")

    def __init__(self, datos: DatosGateway, html: HtmlGateway) -> None:
        SeoLoader.__init__(self, datos)
        LmsLoader.__init__(self, datos, html)
        EditorialLoader.__init__(self, datos, html)

        # Deducir rutas según la arquitectura física por Bounded Contexts
        self.brand_path = "config/brand.yaml"
        self.footer_path = "config/footer.yaml"

        self.home_sections_path = "content/home_sections.yaml"
        self.legal_path = "content/legal.yaml"
        self.planes_path = "content/planes.yaml"
        self.landings_path = "content/landings.yaml"

        self.seo_path = "seo/seo.yaml"

        self.geography_path = "meta/geografia.yaml"
        self.industry_path = "meta/industrias.yaml"

        self._cached_contenido: ContenidoModel | None = None
        self._cached_geografia: dict[str, Any] | None = None
        self._cached_industrias: IndustriaModel | None = None
        self._cached_landings: LandingCampaignsContainerModel | None = None
        self._cached_planes: list[TelemetryPlanModel] | None = None

    def get_contenido(self) -> ContenidoModel:
        if self._cached_contenido is None:
            pie: dict[str, Any] = self.datos.leer(self.footer_path)
            contenido: dict[str, Any] = {
                "brand": self.datos.leer(self.brand_path),
                "content": self.datos.leer(self.home_sections_path),
                "seo": self.datos.leer(self.seo_path),
                "legal_pages": self.datos.leer(self.legal_path),
                "footer": {**pie, "navigation_groups": self._grupos_del_pie(pie.get("navigation_groups", []))},
            }
            self._cached_contenido = ContenidoModel.model_validate(contenido)
        return self._cached_contenido

    def _grupos_del_pie(self, configurados: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Los de footer.yaml, más Cobertura e Industrias, que salen de sus propios datos."""
        propios = [grupo for grupo in configurados if grupo.get("title") not in ("Cobertura", "Industrias")]
        if not any(grupo.get("title") == "Navegación" for grupo in propios):
            propios.insert(0, _NAVEGACION_POR_DEFECTO)
        cobertura: dict[str, Any] = {"title": "Cobertura", "links": self._enlaces_de_cobertura()}
        industrias: dict[str, Any] = {"title": "Industrias", "links": self._enlaces_de_industrias()}
        return [*propios, cobertura, industrias]

    def _enlaces_de_cobertura(self) -> list[dict[str, str]]:
        provincias: dict[str, Any] = self.get_geografia().get("localidades", {})
        return [
            {"label": nombre, "href": f"/{provincia}/{municipio}/{localidad}"}
            for provincia, municipios in provincias.items()
            for municipio, localidades in municipios.items()
            for localidad, nombre in localidades.items()
        ]

    def _enlaces_de_industrias(self) -> list[dict[str, str]]:
        return [
            {"label": nombre.removeprefix("Industria ").removeprefix("de "), "href": f"/industria/{clave}"}
            for clave, nombre in self.get_industrias().industrias.items()
        ]

    def get_lugares_atendidos(self) -> list[str]:
        """Municipios y localidades de la cobertura en campo (data/meta/geografia.yaml)."""
        geografia = self.get_geografia()
        lugares = list(geografia["nombres"]["municipios"].values())
        for municipios in geografia["localidades"].values():
            for localidades in municipios.values():
                lugares.extend(localidades.values())
        return lugares

    def get_lugares_lejanos(self) -> list[str]:
        """Lugares donde el bot avisa que no hay trabajo en campo (data/asistente/zonas.yaml)."""
        zonas: dict[str, Any] = self.datos.leer("asistente/zonas.yaml")
        return list(zonas["fuera"])

    def get_geografia(self) -> dict[str, Any]:
        if self._cached_geografia is None:
            self._cached_geografia = self.datos.leer(self.geography_path)
        return self._cached_geografia or {}

    def get_industrias(self) -> IndustriaModel:
        if self._cached_industrias is None:
            raw_data: dict[str, Any] = self.datos.leer(self.industry_path)
            self._cached_industrias = IndustriaModel(**raw_data)
        return self._cached_industrias

    def get_planes(self) -> list[TelemetryPlanModel]:
        if self._cached_planes is None:
            raw_data: dict[str, Any] = self.datos.leer(self.planes_path)
            self._cached_planes = [TelemetryPlanModel.model_validate(plan) for plan in raw_data.get("planes", [])]
        return self._cached_planes

    def get_landing_campaigns(self) -> LandingCampaignsContainerModel:
        if self._cached_landings is None:
            if self.datos.existe(self.landings_path):
                raw_data: dict[str, Any] = self.datos.leer(self.landings_path)
                self._cached_landings = LandingCampaignsContainerModel.model_validate(raw_data)
            else:
                raise FileNotFoundError(f"No se encontró el archivo de landings en {self.landings_path}")
        return self._cached_landings

    def get_landing_campaign(self, slug: str) -> LandingCampaignModel | None:
        # La clave del YAML es el slug con guiones bajos, salvo donde el slug cambió (#242).
        clave = {"montaje-electromecanico-bt": "obras_montaje"}.get(slug, slug.replace("-", "_"))
        campania = getattr(self.get_landing_campaigns(), clave, None)
        return campania if isinstance(campania, LandingCampaignModel) else None
