"""src/application/content/data_service.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
import os
from typing import Any, cast

import yaml  # type: ignore
from pydantic import ValidationError

from src.application.content.content_dto import (
    CasoModel,
    CasosContainerModel,
    ContenidoModel,
    GuiaModel,
    GuiasContainerModel,
    IndustriaModel,
    LandingCampaignModel,
    LandingCampaignsContainerModel,
    TelemetryPlanModel,
)
from src.application.content.markdown_parser import MarkdownParser
from src.application.content.pricing_service import PricingService
from src.application.lms.course_dto import (
    CourseModel,
    CursosContainerModel,
    InstructoresContainerModel,
    InstructorModel,
    LessonModel,
    QuizModel,
)
from src.application.lms.course_mapper import to_course_model
from src.application.seo.seo_dto import (
    IndexNowModel,
    LandingContentModel,
    PlantillasGeoModel,
    RobotsModel,
    SecurityTxtModel,
    SitemapLastmodModel,
    TarjetasOgModel,
)

ANIOS_ESCOLARES_ALUMNOS: tuple[int, ...] = (4, 5, 6)


def agrupar_cursos_academicos_por_anio(cursos: list[CourseModel]) -> dict[int, list[CourseModel]]:
    """Agrupa los cursos de alumnos por año escolar (4, 5 y 6). Los de clientes se ignoran."""
    grupos: dict[int, list[CourseModel]] = {anio: [] for anio in ANIOS_ESCOLARES_ALUMNOS}
    for curso in cursos:
        if curso.academic_only and curso.anio_escolar in grupos:
            grupos[curso.anio_escolar].append(curso)
    return grupos


logger = logging.getLogger(__name__)


class DataService:
    def __init__(self, data_dir: str | None = None) -> None:
        self.data_dir: str = data_dir if data_dir is not None else "data"
        self.pricing_service = PricingService(data_dir=self.data_dir)

        # Deducir rutas según la arquitectura física por Bounded Contexts
        self.brand_path = os.path.join(self.data_dir, "config", "brand.yaml")
        self.footer_path = os.path.join(self.data_dir, "config", "footer.yaml")
        self.redirects_path = os.path.join(self.data_dir, "config", "redirects.yaml")

        self.home_sections_path = os.path.join(self.data_dir, "content", "home_sections.yaml")
        self.legal_path = os.path.join(self.data_dir, "content", "legal.yaml")
        self.planes_path = os.path.join(self.data_dir, "content", "planes.yaml")
        self.landings_path = os.path.join(self.data_dir, "content", "landings.yaml")

        self.seo_path = os.path.join(self.data_dir, "seo", "seo.yaml")
        self.og_cards_path = os.path.join(self.data_dir, "config", "og_cards.yaml")
        self.landing_content_path = os.path.join(self.data_dir, "seo", "landing_content.yaml")
        self.plantillas_geo_path = os.path.join(self.data_dir, "seo", "plantillas_geo.yaml")
        self.plantillas_industria_path = os.path.join(self.data_dir, "seo", "plantillas_industria.yaml")
        self.robots_path = os.path.join(self.data_dir, "config", "robots.yaml")
        self.security_txt_path = os.path.join(self.data_dir, "config", "security_txt.yaml")
        self.sitemap_lastmod_path = os.path.join(self.data_dir, "config", "sitemap_lastmod.yaml")

        self.geography_path = os.path.join(self.data_dir, "meta", "geografia.yaml")
        self.industry_path = os.path.join(self.data_dir, "meta", "industrias.yaml")

        self.instructors_path = os.path.join(self.data_dir, "core", "instructores.yaml")
        self.courses_dir = os.path.join(self.data_dir, "core", "cursos")
        self.cases_dir = os.path.join(self.data_dir, "core", "casos")
        self.guias_dir = os.path.join(self.data_dir, "core", "guias")

        self.markdown_parser = MarkdownParser()

        self._cached_contenido: ContenidoModel | None = None
        self._cached_geografia: dict[str, Any] | None = None
        self._cached_plantillas_geo: PlantillasGeoModel | None = None
        self._cached_robots: RobotsModel | None = None
        self._cached_security_txt: SecurityTxtModel | None = None
        self._cached_sitemap_lastmod: SitemapLastmodModel | None = None
        self._cached_industrias: IndustriaModel | None = None
        self._cached_cursos: CursosContainerModel | None = None
        self._cached_landings: LandingCampaignsContainerModel | None = None
        self._cached_instructores: dict[str, InstructorModel] | None = None
        self._cached_redirects: dict[str, str] | None = None
        self._cached_landing_content: LandingContentModel | None = None
        self._cached_casos: CasosContainerModel | None = None
        self._cached_guias: GuiasContainerModel | None = None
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
                label = nombre_industria.replace("Industria ", "")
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

    def get_geografia(self) -> dict[str, Any]:
        if self._cached_geografia is None:
            with open(self.geography_path, encoding="utf-8") as f:
                loaded: dict[str, Any] = yaml.safe_load(f) or {}
                self._cached_geografia = loaded
        return self._cached_geografia or {}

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

    def get_industrias(self) -> IndustriaModel:
        if self._cached_industrias is None:
            with open(self.industry_path, encoding="utf-8") as f:
                raw_data: dict[str, Any] = yaml.safe_load(f) or {}
            self._cached_industrias = IndustriaModel(**raw_data)
        return self._cached_industrias

    def get_cursos_container(self) -> CursosContainerModel:
        if self._cached_cursos is None:
            cursos_list: list[CourseModel] = []
            instructores = self.get_instructores_dict()

            if os.path.exists(self.courses_dir):
                for folder_name in sorted(os.listdir(self.courses_dir)):
                    curso_folder_path = os.path.join(self.courses_dir, folder_name)
                    if os.path.isdir(curso_folder_path):
                        curso_yaml_path = os.path.join(curso_folder_path, "curso.yaml")
                        if os.path.exists(curso_yaml_path):
                            with open(curso_yaml_path, encoding="utf-8") as f:
                                curso_data: dict[str, Any] = yaml.safe_load(f) or {}

                                # Cargar lecciones markdown locales al curso
                                if "sections" in curso_data:
                                    for seccion in curso_data["sections"]:
                                        if "chapters" in seccion:
                                            for chapter in seccion["chapters"]:
                                                if "items" in chapter:
                                                    for item in chapter["items"]:
                                                        if item.get("type") == "lesson" and item.get("content_file"):
                                                            file_path = os.path.join(
                                                                curso_folder_path, "lecciones", item["content_file"]
                                                            )
                                                            if os.path.exists(file_path):
                                                                with open(file_path, encoding="utf-8") as cf:
                                                                    raw_markdown = cf.read()
                                                                    item["content"] = self.markdown_parser.to_html(
                                                                        raw_markdown
                                                                    )
                                                            else:
                                                                item["content"] = (
                                                                    f"<p class='error'>Error: No se encontró el archivo de contenido en {file_path}</p>"
                                                                )

                                # Delegar la hidratación/resolución del instructor al mapper
                                course_model = to_course_model(curso_data, instructores)
                                cursos_list.append(course_model)

            self._cached_cursos = CursosContainerModel(cursos=cursos_list)
        return self._cached_cursos

    def get_instructores_dict(self) -> dict[str, InstructorModel]:
        if self._cached_instructores is None:
            with open(self.instructors_path, encoding="utf-8") as f:
                raw_data: dict[str, Any] = yaml.safe_load(f) or {"instructores": []}

            container = InstructoresContainerModel(**raw_data)
            self._cached_instructores = {inst.id: inst for inst in container.instructores}
        return self._cached_instructores

    def get_cursos(self) -> list[CourseModel]:
        return self.get_cursos_container().cursos

    def get_cursos_publicos(self) -> list[CourseModel]:
        return [c for c in self.get_cursos() if not c.academic_only]

    def get_cursos_academicos_por_anio(self) -> dict[int, list[CourseModel]]:
        return agrupar_cursos_academicos_por_anio(self.get_cursos())

    def get_curso_por_slug(self, slug: str) -> CourseModel | None:
        for curso in self.get_cursos():
            if curso.slug == slug:
                return curso
        return None

    def get_leccion(self, curso_slug: str, leccion_slug: str) -> tuple[CourseModel, LessonModel | QuizModel] | None:
        curso = self.get_curso_por_slug(curso_slug)
        if not curso:
            return None
        for seccion in curso.sections:
            for chapter in seccion.chapters:
                for item in chapter.items:
                    if item.slug == leccion_slug:
                        return curso, item
        return None

    def get_instructor_por_id(self, instructor_id: str) -> InstructorModel | None:
        return self.get_instructores_dict().get(instructor_id)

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

    def _cargar_caso(self, ruta: str, carpeta: str) -> CasoModel | None:
        """Un caso inválido se saltea y se registra: no puede tirar toda la sección.

        La validación estricta está en scripts/validate_content.py (CI). El log lleva solo
        campos y tipo de error, nunca los valores del archivo.
        """
        try:
            with open(ruta, encoding="utf-8") as f:
                caso_data: dict[str, Any] = yaml.safe_load(f) or {}
            if caso_data.get("content"):
                caso_data["content"] = self.markdown_parser.to_html(caso_data["content"])
            return CasoModel.model_validate(caso_data)
        except ValidationError as e:
            motivo = "; ".join(
                f"{'.'.join(str(p) for p in err['loc']) or 'caso'}: {err['msg']}"
                for err in e.errors(include_input=False, include_url=False)
            )
        except (yaml.YAMLError, ValueError, TypeError, AttributeError) as e:
            motivo = type(e).__name__
        logger.error("Caso omitido por inválido: slug=%s motivo=%s", carpeta, motivo)
        return None

    def get_casos_container(self) -> CasosContainerModel:
        if self._cached_casos is None:
            casos_list: list[CasoModel] = []

            if os.path.exists(self.cases_dir):
                for folder_name in sorted(os.listdir(self.cases_dir)):
                    caso_folder_path = os.path.join(self.cases_dir, folder_name)
                    if os.path.isdir(caso_folder_path):
                        caso_yaml_path = os.path.join(caso_folder_path, "caso.yaml")
                        if os.path.exists(caso_yaml_path):
                            caso = self._cargar_caso(caso_yaml_path, folder_name)
                            if caso:
                                casos_list.append(caso)

            self._cached_casos = CasosContainerModel(casos=casos_list)
        return self._cached_casos

    def get_casos(self) -> list[CasoModel]:
        return self.get_casos_container().casos

    def get_caso_por_slug(self, slug: str) -> CasoModel | None:
        for caso in self.get_casos():
            if caso.slug == slug:
                return caso
        return None

    def get_guias_container(self) -> GuiasContainerModel:
        if self._cached_guias is None:
            guias_list: list[GuiaModel] = []

            if os.path.exists(self.guias_dir):
                for folder_name in sorted(os.listdir(self.guias_dir)):
                    guia_folder_path = os.path.join(self.guias_dir, folder_name)
                    if os.path.isdir(guia_folder_path):
                        guia_yaml_path = os.path.join(guia_folder_path, "guia.yaml")
                        if os.path.exists(guia_yaml_path):
                            with open(guia_yaml_path, encoding="utf-8") as f:
                                guia_data: dict[str, Any] = yaml.safe_load(f) or {}
                            if guia_data.get("content"):
                                guia_data["content"] = self.markdown_parser.to_html(guia_data["content"])
                            guias_list.append(GuiaModel.model_validate(guia_data))

            self._cached_guias = GuiasContainerModel(guias=guias_list)
        return self._cached_guias

    def get_guias(self) -> list[GuiaModel]:
        return self.get_guias_container().guias

    def get_guia_por_slug(self, slug: str) -> GuiaModel | None:
        for guia in self.get_guias():
            if guia.slug == slug:
                return guia
        return None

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
