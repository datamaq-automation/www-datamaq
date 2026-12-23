"""src/application/seo/use_cases/seo_loader.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import os
from typing import Any, cast

import yaml

from src.application.seo.dtos.seo_dto import (
    IndexNowModel,
    LandingContentModel,
    PlantillasGeoModel,
    RobotsModel,
    SecurityTxtModel,
    SitemapLastmodModel,
    TarjetasOgModel,
)


class SeoLoader:
    """Lee la configuración de SEO y rastreo."""

    def __init__(self, data_dir: str | None = None) -> None:
        self.data_dir: str = data_dir if data_dir is not None else "data"
        self.og_cards_path = os.path.join(self.data_dir, "config", "og_cards.yaml")
        self.landing_content_path = os.path.join(self.data_dir, "seo", "landing_content.yaml")
        self.plantillas_geo_path = os.path.join(self.data_dir, "seo", "plantillas_geo.yaml")
        self.plantillas_industria_path = os.path.join(self.data_dir, "seo", "plantillas_industria.yaml")
        self.robots_path = os.path.join(self.data_dir, "config", "robots.yaml")
        self.security_txt_path = os.path.join(self.data_dir, "config", "security_txt.yaml")
        self.sitemap_lastmod_path = os.path.join(self.data_dir, "config", "sitemap_lastmod.yaml")
        self.redirects_path = os.path.join(self.data_dir, "config", "redirects.yaml")
        self._cached_plantillas_geo: PlantillasGeoModel | None = None
        self._cached_robots: RobotsModel | None = None
        self._cached_security_txt: SecurityTxtModel | None = None
        self._cached_sitemap_lastmod: SitemapLastmodModel | None = None
        self._cached_redirects: dict[str, str] | None = None
        self._cached_landing_content: LandingContentModel | None = None

    def get_tarjetas_og(self) -> TarjetasOgModel:
        """Imágenes para compartir propias de algunas páginas (og_cards.yaml)."""
        with open(self.og_cards_path, encoding="utf-8") as f:
            return TarjetasOgModel.model_validate(yaml.safe_load(f))

    def get_plantillas_geo(self) -> PlantillasGeoModel:
        """Plantillas de provincia, municipio y localidad (plantillas_geo.yaml) e industria (plantillas_industria.yaml)."""
        if self._cached_plantillas_geo is None:
            with open(self.plantillas_geo_path, encoding="utf-8") as f:
                raw_data: dict[str, Any] = yaml.safe_load(f) or {}
            # Industria vive en su propio archivo: su <lastmod> no depende de las páginas geo (#107).
            with open(self.plantillas_industria_path, encoding="utf-8") as f:
                raw_industria: dict[str, Any] = yaml.safe_load(f) or {}
            raw_data["industria"] = raw_industria.get("industria")
            self._cached_plantillas_geo = PlantillasGeoModel.model_validate(raw_data)
        return self._cached_plantillas_geo

    def get_robots(self) -> RobotsModel:
        """Política de crawlers de data/config/robots.yaml."""
        if self._cached_robots is None:
            with open(self.robots_path, encoding="utf-8") as f:
                raw_data: dict[str, Any] = yaml.safe_load(f) or {}
            self._cached_robots = RobotsModel.model_validate(raw_data)
        return self._cached_robots

    def get_security_txt(self) -> SecurityTxtModel:
        """Campos de security.txt (RFC 9116) de data/config/security_txt.yaml."""
        if self._cached_security_txt is None:
            with open(self.security_txt_path, encoding="utf-8") as f:
                raw_data: dict[str, Any] = yaml.safe_load(f) or {}
            self._cached_security_txt = SecurityTxtModel.model_validate(raw_data)
        return self._cached_security_txt

    def get_indexnow(self) -> IndexNowModel:
        """Clave de IndexNow (data/config/indexnow.yaml). Se lee al pedirla: es un archivo de dos líneas."""
        with open(os.path.join(self.data_dir, "config", "indexnow.yaml"), encoding="utf-8") as f:
            return IndexNowModel.model_validate(yaml.safe_load(f))

    def get_commits_ignorados_lastmod(self) -> frozenset[str]:
        """Hashes de commits de data/ que no cuentan para el lastmod (data/config/sitemap_lastmod.yaml)."""
        if self._cached_sitemap_lastmod is None:
            with open(self.sitemap_lastmod_path, encoding="utf-8") as f:
                raw_data: dict[str, Any] = yaml.safe_load(f) or {}
            self._cached_sitemap_lastmod = SitemapLastmodModel.model_validate(raw_data)
        return frozenset(commit.hash for commit in self._cached_sitemap_lastmod.commits_ignorados)

    def get_redirects(self) -> dict[str, str]:
        if self._cached_redirects is None:
            self._cached_redirects = {}
            if self.redirects_path and os.path.exists(self.redirects_path):
                with open(self.redirects_path, encoding="utf-8") as f:
                    raw_data: dict[str, Any] = yaml.safe_load(f) or {}
                redirects_raw = cast(dict[str, str], raw_data.get("redirects", {}))
                if isinstance(redirects_raw, dict):
                    for k, v in redirects_raw.items():
                        self._cached_redirects[str(k)] = str(v)
        return self._cached_redirects

    def get_landing_content(self) -> LandingContentModel:
        if self._cached_landing_content is None:
            self._cached_landing_content = LandingContentModel()
            if self.landing_content_path and os.path.exists(self.landing_content_path):
                with open(self.landing_content_path, encoding="utf-8") as f:
                    raw_data: dict[str, Any] = yaml.safe_load(f) or {}
                self._cached_landing_content = LandingContentModel.model_validate(raw_data)
        return self._cached_landing_content
