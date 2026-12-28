"""src/application/seo/use_cases/seo_loader.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from typing import cast

from src.application.seo.dtos.seo_dto import (
    IndexNowModel,
    LandingContentModel,
    PlantillasGeoModel,
    RobotsModel,
    SecurityTxtModel,
    SitemapLastmodModel,
    TarjetasOgModel,
)
from src.domain.content.ports import DatosGateway


class SeoLoader:
    """Lee la configuración de SEO y rastreo."""

    def __init__(self, datos: DatosGateway) -> None:
        self.datos = datos
        self.og_cards_path = "config/og_cards.yaml"
        self.landing_content_path = "seo/landing_content.yaml"
        self.plantillas_geo_path = "seo/plantillas_geo.yaml"
        self.plantillas_industria_path = "seo/plantillas_industria.yaml"
        self.robots_path = "config/robots.yaml"
        self.security_txt_path = "config/security_txt.yaml"
        self.sitemap_lastmod_path = "config/sitemap_lastmod.yaml"
        self.redirects_path = "config/redirects.yaml"
        self._cached_plantillas_geo: PlantillasGeoModel | None = None
        self._cached_robots: RobotsModel | None = None
        self._cached_security_txt: SecurityTxtModel | None = None
        self._cached_sitemap_lastmod: SitemapLastmodModel | None = None
        self._cached_redirects: dict[str, str] | None = None
        self._cached_landing_content: LandingContentModel | None = None

    def get_tarjetas_og(self) -> TarjetasOgModel:
        """Imágenes para compartir propias de algunas páginas (og_cards.yaml)."""
        return TarjetasOgModel.model_validate(self.datos.leer(self.og_cards_path))

    def get_plantillas_geo(self) -> PlantillasGeoModel:
        """Plantillas de provincia, municipio y localidad (plantillas_geo.yaml) e industria (plantillas_industria.yaml)."""
        if self._cached_plantillas_geo is None:
            raw_data: dict[str, object] = self.datos.leer(self.plantillas_geo_path)
            # Industria vive en su propio archivo: su <lastmod> no depende de las páginas geo (#107).
            raw_industria: dict[str, object] = self.datos.leer(self.plantillas_industria_path)
            raw_data["industria"] = raw_industria.get("industria")
            self._cached_plantillas_geo = PlantillasGeoModel.model_validate(raw_data)
        return self._cached_plantillas_geo

    def get_robots(self) -> RobotsModel:
        """Política de crawlers de data/config/robots.yaml."""
        if self._cached_robots is None:
            raw_data: dict[str, object] = self.datos.leer(self.robots_path)
            self._cached_robots = RobotsModel.model_validate(raw_data)
        return self._cached_robots

    def get_security_txt(self) -> SecurityTxtModel:
        """Campos de security.txt (RFC 9116) de data/config/security_txt.yaml."""
        if self._cached_security_txt is None:
            raw_data: dict[str, object] = self.datos.leer(self.security_txt_path)
            self._cached_security_txt = SecurityTxtModel.model_validate(raw_data)
        return self._cached_security_txt

    def get_indexnow(self) -> IndexNowModel:
        """Clave de IndexNow (data/config/indexnow.yaml). Se lee al pedirla: es un archivo de dos líneas."""
        return IndexNowModel.model_validate(self.datos.leer("config/indexnow.yaml"))

    def get_commits_ignorados_lastmod(self) -> frozenset[str]:
        """Hashes de commits de data/ que no cuentan para el lastmod (data/config/sitemap_lastmod.yaml)."""
        if self._cached_sitemap_lastmod is None:
            raw_data: dict[str, object] = self.datos.leer(self.sitemap_lastmod_path)
            self._cached_sitemap_lastmod = SitemapLastmodModel.model_validate(raw_data)
        return frozenset(commit.hash for commit in self._cached_sitemap_lastmod.commits_ignorados)

    def get_redirects(self) -> dict[str, str]:
        if self._cached_redirects is None:
            self._cached_redirects = {}
            if self.datos.existe(self.redirects_path):
                raw_data: dict[str, object] = self.datos.leer(self.redirects_path)
                redirects_raw = cast(dict[str, str], raw_data.get("redirects", {}))
                if isinstance(redirects_raw, dict):
                    for k, v in redirects_raw.items():
                        self._cached_redirects[str(k)] = str(v)
        return self._cached_redirects

    def get_landing_content(self) -> LandingContentModel:
        if self._cached_landing_content is None:
            self._cached_landing_content = LandingContentModel()
            if self.datos.existe(self.landing_content_path):
                raw_data: dict[str, object] = self.datos.leer(self.landing_content_path)
                self._cached_landing_content = LandingContentModel.model_validate(raw_data)
        return self._cached_landing_content
