"""src/application/content/use_cases/data_service.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import os
from typing import Any

import yaml

from src.application.content.dtos.content_dto import (
    ContenidoModel,
    IndustriaModel,
    LandingCampaignModel,
    LandingCampaignsContainerModel,
    TelemetryPlanModel,
)
from src.application.content.use_cases.editorial_loader import EditorialLoader
from src.application.content.use_cases.pricing_service import PricingService
from src.application.lms.use_cases.lms_loader import LmsLoader
from src.application.seo.use_cases.seo_loader import SeoLoader


class DataService(SeoLoader, LmsLoader, EditorialLoader):
    """Contenido del sitio. SEO, cursos, casos y guías se heredan de su cargador."""

    def get_canal_contacto(self) -> dict[str, Any]:
        """Textos y mapa de líneas para los botones de contacto (data/config/canal_contacto.yaml)."""
        with open(os.path.join(self.data_dir, "config", "canal_contacto.yaml"), encoding="utf-8") as f:
            return yaml.safe_load(f) or {}

    def __init__(self, data_dir: str | None = None) -> None:
        SeoLoader.__init__(self, data_dir)
        LmsLoader.__init__(self, data_dir)
        EditorialLoader.__init__(self, data_dir)
        self.pricing_service = PricingService(data_dir=self.data_dir)

        # Deducir rutas según la arquitectura física por Bounded Contexts
        self.brand_path = os.path.join(self.data_dir, "config", "brand.yaml")
        self.footer_path = os.path.join(self.data_dir, "config", "footer.yaml")

        self.home_sections_path = os.path.join(self.data_dir, "content", "home_sections.yaml")
        self.legal_path = os.path.join(self.data_dir, "content", "legal.yaml")
        self.planes_path = os.path.join(self.data_dir, "content", "planes.yaml")
        self.landings_path = os.path.join(self.data_dir, "content", "landings.yaml")

        self.seo_path = os.path.join(self.data_dir, "seo", "seo.yaml")

        self.geography_path = os.path.join(self.data_dir, "meta", "geografia.yaml")
        self.industry_path = os.path.join(self.data_dir, "meta", "industrias.yaml")

        self._cached_contenido: ContenidoModel | None = None
        self._cached_geografia: dict[str, Any] | None = None
        self._cached_industrias: IndustriaModel | None = None
        self._cached_landings: LandingCampaignsContainerModel | None = None
        self._cached_planes: list[TelemetryPlanModel] | None = None

    def get_contenido(self) -> ContenidoModel:
        if self._cached_contenido is None:
            # Leer los archivos separados del CMS
            with open(self.brand_path, encoding="utf-8") as f:
                brand_data: dict[str, Any] = yaml.safe_load(f) or {}

            with open(self.home_sections_path, encoding="utf-8") as f:
                home_sections_data: dict[str, Any] = yaml.safe_load(f) or {}

            with open(self.legal_path, encoding="utf-8") as f:
                legal_data: dict[str, Any] = yaml.safe_load(f) or {}

            with open(self.seo_path, encoding="utf-8") as f:
                seo_data: dict[str, Any] = yaml.safe_load(f) or {}

            with open(self.footer_path, encoding="utf-8") as f:
                footer_data: dict[str, Any] = yaml.safe_load(f) or {}

            # Reconstruir el diccionario compatible con ContenidoModel
            raw_data: dict[str, Any] = {
                "brand": brand_data,
                "content": home_sections_data,
                "seo": seo_data,
                "legal_pages": legal_data,
                "footer": footer_data,
            }

            # --- Generar Footer Dinámico ---
            if "navigation_groups" not in raw_data["footer"]:
                raw_data["footer"]["navigation_groups"] = []

            # 1. Grupo de Navegación (mantener o definir por defecto)
            nav_group: dict[str, Any] | None = None
            for group in raw_data["footer"].get("navigation_groups", []):
                if group.get("title") == "Navegación":
                    nav_group = group
                    break

            if not nav_group:
                nav_group = {
                    "title": "Navegación",
                    "links": [
                        {"label": "Inicio", "href": "/"},
                        {"label": "Casos", "href": "/casos"},
                        {"label": "Cursos", "href": "/cursos"},
                        {"label": "Contacto", "href": "/contact"},
                    ],
                }

            # 2. Grupo de Cobertura dinámica
            geografia_data = self.get_geografia()
            cobertura_links: list[dict[str, str]] = []
            localidades: dict[str, Any] = geografia_data.get("localidades", {})
            for provincia_key, provincia in localidades.items():
                for municipio_key, municipio in provincia.items():
                    for localidad_key, nombre_localidad in municipio.items():
                        cobertura_links.append(
                            {
                                "label": nombre_localidad,
                                "href": f"/{provincia_key}/{municipio_key}/{localidad_key}",
                            }
                        )

            cobertura_group: dict[str, Any] = {"title": "Cobertura", "links": cobertura_links}

            # 3. Grupo de Industrias dinámica
            industrias_data = self.get_industrias()
            industrias_links: list[dict[str, str]] = []
            for industria_key, nombre_industria in industrias_data.industrias.items():
                label = nombre_industria.removeprefix("Industria ").removeprefix("de ")
                industrias_links.append({"label": label, "href": f"/industria/{industria_key}"})

            industrias_group: dict[str, Any] = {"title": "Industrias", "links": industrias_links}

            # Preservar grupos configurados en footer.yaml (Navegación, Servicios Industriales, etc.)
            custom_groups: list[dict[str, Any]] = [
                group
                for group in raw_data["footer"].get("navigation_groups", [])
                if group.get("title") not in ("Cobertura", "Industrias")
            ]
            if not any(group.get("title") == "Navegación" for group in custom_groups):
                custom_groups.insert(0, nav_group)

            raw_data["footer"]["navigation_groups"] = [*custom_groups, cobertura_group, industrias_group]

            self._cached_contenido = ContenidoModel.model_validate(raw_data)
        return self._cached_contenido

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
        with open(os.path.join(self.data_dir, "asistente", "zonas.yaml"), encoding="utf-8") as f:
            return list(yaml.safe_load(f)["fuera"])

    def get_geografia(self) -> dict[str, Any]:
        if self._cached_geografia is None:
            with open(self.geography_path, encoding="utf-8") as f:
                loaded: dict[str, Any] = yaml.safe_load(f) or {}
                self._cached_geografia = loaded
        return self._cached_geografia or {}

    def get_industrias(self) -> IndustriaModel:
        if self._cached_industrias is None:
            with open(self.industry_path, encoding="utf-8") as f:
                raw_data: dict[str, Any] = yaml.safe_load(f) or {}
            self._cached_industrias = IndustriaModel(**raw_data)
        return self._cached_industrias

    def get_pricing_service(self) -> PricingService:
        return self.pricing_service

    def get_planes(self) -> list[TelemetryPlanModel]:
        if self._cached_planes is None:
            with open(self.planes_path, encoding="utf-8") as f:
                raw_data: dict[str, Any] = yaml.safe_load(f) or {}
            planes: list[TelemetryPlanModel] = []
            for plan in raw_data.get("planes", []):
                plan_model = TelemetryPlanModel.model_validate(plan)
                plan_model.price = self.pricing_service.get_plan_display_price(
                    plan_model.id, default_price=plan_model.price
                )
                planes.append(plan_model)
            self._cached_planes = planes
        return self._cached_planes

    def get_landing_campaigns(self) -> LandingCampaignsContainerModel:
        if self._cached_landings is None:
            if os.path.exists(self.landings_path):
                with open(self.landings_path, encoding="utf-8") as f:
                    raw_data: dict[str, Any] = yaml.safe_load(f) or {}
                self._cached_landings = LandingCampaignsContainerModel.model_validate(raw_data)
            else:
                raise FileNotFoundError(f"No se encontró el archivo de landings en {self.landings_path}")
        return self._cached_landings

    def get_landing_campaign(self, slug: str) -> LandingCampaignModel | None:
        campaigns = self.get_landing_campaigns()
        if slug == "calidad-energia":
            return campaigns.calidad_energia
        elif slug == "telemetria-industrial":
            return campaigns.telemetria_industrial
        elif slug == "adquisicion-datos-produccion":
            return campaigns.adquisicion_datos_produccion
        elif slug == "planos-electricos":
            return campaigns.planos_electricos
        elif slug == "montaje-electromecanico-bt":
            return campaigns.obras_montaje
        elif slug == "eficiencia-energetica":
            return campaigns.eficiencia_energetica
        elif slug == "electronica-industrial-grafica-papelera":
            return campaigns.electronica_industrial_grafica_papelera
        elif slug == "factor-potencia":
            return campaigns.factor_potencia
        elif slug == "control-demanda":
            return campaigns.control_demanda
        return None
