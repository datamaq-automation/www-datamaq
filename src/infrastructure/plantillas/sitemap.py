"""src/infrastructure/plantillas/sitemap.py — Construcción de URLs para sitemap.xml."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from src.application.content.use_cases.data_service import DataService
from src.infrastructure.plantillas import lastmod as lastmod_util
from src.infrastructure.settings.config import config

_LANDINGS_SITEMAP: tuple[str, ...] = (
    "instalacion-powermeter",
    "calidad-energia",
    "factor-potencia",
    "control-demanda",
    "telemetria-industrial",
    "adquisicion-datos-produccion",
    "planos-electricos",
    "montaje-electromecanico-bt",
    "eficiencia-energetica",
    "electronica-industrial-grafica-papelera",
)


def _urls_fijas(base_url: str, fecha: Callable[..., str | None]) -> list[dict[str, str | None]]:
    landings = fecha("data/content/landings.yaml", "data/seo/landing_content.yaml")
    urls: list[dict[str, str | None]] = [
        {
            "loc": f"{base_url}/",
            "lastmod": fecha("data/content/home_sections.yaml", "data/seo/seo.yaml"),
            "changefreq": "monthly",
            "priority": "1.0",
        },
        *[
            {"loc": f"{base_url}/landing/{slug}", "lastmod": landings, "changefreq": "monthly", "priority": "0.9"}
            for slug in _LANDINGS_SITEMAP
        ],
        {
            "loc": f"{base_url}/contact",
            "lastmod": fecha("data/content/home_sections.yaml"),
            "changefreq": "monthly",
            "priority": "0.6",
        },
        {
            "loc": f"{base_url}/terminos-y-condiciones",
            "lastmod": fecha("data/content/legal.yaml"),
            "changefreq": "yearly",
            "priority": "0.3",
        },
        {
            "loc": f"{base_url}/privacidad",
            "lastmod": fecha("data/content/legal.yaml"),
            "changefreq": "yearly",
            "priority": "0.3",
        },
        {"loc": f"{base_url}/cursos", "lastmod": fecha("data/core/cursos"), "changefreq": "monthly", "priority": "0.5"},
        {"loc": f"{base_url}/casos", "lastmod": fecha("data/core/casos"), "changefreq": "monthly", "priority": "0.8"},
        {"loc": f"{base_url}/guias", "lastmod": fecha("data/core/guias"), "changefreq": "monthly", "priority": "0.8"},
    ]
    return urls


def _urls_geografia(
    service: DataService, base_url: str, fecha: Callable[..., str | None]
) -> list[dict[str, str | None]]:
    geo = fecha("data/meta/geografia.yaml", "data/seo/plantillas_geo.yaml")
    urls: list[dict[str, str | None]] = []
    localidades = service.get_geografia().get("localidades", {})
    for provincia_key, provincia in localidades.items():
        urls.append({"loc": f"{base_url}/{provincia_key}", "lastmod": geo, "changefreq": "monthly", "priority": "0.6"})
        for municipio_key, municipio in provincia.items():
            urls.append(
                {
                    "loc": f"{base_url}/{provincia_key}/{municipio_key}",
                    "lastmod": geo,
                    "changefreq": "monthly",
                    "priority": "0.6",
                }
            )
            for localidad_key in municipio.keys():
                urls.append(
                    {
                        "loc": f"{base_url}/{provincia_key}/{municipio_key}/{localidad_key}",
                        "lastmod": geo,
                        "changefreq": "monthly",
                        "priority": "0.7",
                    }
                )
    return urls


def _urls_catalogo(
    service: DataService, base_url: str, fecha: Callable[..., str | None]
) -> list[dict[str, str | None]]:
    urls: list[dict[str, str | None]] = []
    ind_lastmod = fecha("data/meta/industrias.yaml", "data/seo/plantillas_industria.yaml")
    for industria_key in service.get_industrias().industrias.keys():
        urls.append(
            {
                "loc": f"{base_url}/industria/{industria_key}",
                "lastmod": ind_lastmod,
                "changefreq": "monthly",
                "priority": "0.7",
            }
        )
    for curso in service.get_cursos_publicos():
        urls.append(
            {
                "loc": f"{base_url}/cursos/{curso.slug}",
                "lastmod": fecha(f"data/core/cursos/{curso.slug}"),
                "changefreq": "monthly",
                "priority": "0.4",
            }
        )
    inst_lastmod = fecha("data/core/instructores.yaml")
    for instructor_id in service.get_instructores_dict().keys():
        urls.append(
            {
                "loc": f"{base_url}/cursos/instructor/{instructor_id}",
                "lastmod": inst_lastmod,
                "changefreq": "monthly",
                "priority": "0.3",
            }
        )
    for caso in service.get_casos():
        urls.append(
            {
                "loc": f"{base_url}/casos/{caso.slug}",
                "lastmod": fecha(f"data/core/casos/{caso.slug}"),
                "changefreq": "monthly",
                "priority": "0.9",
            }
        )
    for guia in service.get_guias():
        urls.append(
            {
                "loc": f"{base_url}/guias/{guia.slug}",
                "lastmod": fecha(f"data/core/guias/{guia.slug}"),
                "changefreq": "monthly",
                "priority": "0.9",
            }
        )
    return urls


def contexto_sitemap(service: DataService) -> dict[str, Any]:
    """Construye la lista de URLs y fechas lastmod para sitemap.xml."""
    base_url = config.BASE_URL.rstrip("/")
    fechas = lastmod_util.fechas_por_archivo(ignorados=service.get_commits_ignorados_lastmod())

    def fecha(*fuentes: str) -> str | None:
        return lastmod_util.ultima_fecha(fechas, fuentes)

    urls = (
        _urls_fijas(base_url, fecha)
        + _urls_geografia(service, base_url, fecha)
        + _urls_catalogo(service, base_url, fecha)
    )
    return {"urls": urls}
