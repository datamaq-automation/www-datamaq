"""src/infrastructure/plantillas/generador.py — Generación estática del sitio en public/."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from src.application.content.dtos.content_dto import ContenidoModel
from src.application.content.use_cases.data_service import DataService
from src.infrastructure.composicion.content import crear_data_service
from src.infrastructure.plantillas.ctx_cursos import (
    contexto_detalle_curso,
    contexto_instructor,
    contexto_leccion,
    contexto_listado_cursos,
)
from src.infrastructure.plantillas.ctx_editorial import (
    contexto_detalle_caso,
    contexto_detalle_guia,
    contexto_landing,
    contexto_listado_casos,
    contexto_listado_guias,
)
from src.infrastructure.plantillas.ctx_seo import (
    contexto_industria,
    contexto_localidad,
    contexto_municipio,
    contexto_provincia,
)
from src.infrastructure.plantillas.ctx_sitio import (
    contexto_contacto,
    contexto_error_404,
    contexto_error_500,
    contexto_home,
    contexto_privacidad,
    contexto_terminos,
)
from src.infrastructure.plantillas.motor import renderizar, ruta_archivo_publico
from src.infrastructure.plantillas.sitemap import contexto_sitemap
from src.infrastructure.settings.config import config

LANDINGS_PLANTILLAS: tuple[tuple[str, str], ...] = (
    ("calidad-energia", "landings/calidad_energia.html"),
    ("telemetria-industrial", "landings/telemetria_industrial.html"),
    ("adquisicion-datos-produccion", "landings/adquisicion_datos_produccion.html"),
    ("planos-electricos", "landings/planos_electricos.html"),
    ("montaje-electromecanico-bt", "landings/obras_montaje.html"),
    ("eficiencia-energetica", "landings/eficiencia_energetica.html"),
    ("electronica-industrial-grafica-papelera", "landings/electronica_industrial_grafica_papelera.html"),
    ("factor-potencia", "landings/factor_potencia.html"),
    ("control-demanda", "landings/control_demanda.html"),
    ("instalacion-powermeter", "landings/instalacion_powermeter.html"),
)


def _emitir(ruta_web: str, par: tuple[str, dict[str, Any]] | None, public_dir: Path, generados: list[Path]) -> None:
    if par is None:
        return
    plantilla, contexto = par
    destino = ruta_archivo_publico(ruta_web, public_dir=public_dir)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(renderizar(plantilla, contexto), encoding="utf-8")
    generados.append(destino)


def _generar_paginas_base(
    contenido: ContenidoModel, service: DataService, public_dir: Path, generados: list[Path]
) -> None:
    _emitir("/", contexto_home(contenido, service), public_dir, generados)
    _emitir("/contact", contexto_contacto(contenido), public_dir, generados)
    _emitir("/terminos-y-condiciones", contexto_terminos(contenido), public_dir, generados)
    _emitir("/privacidad", contexto_privacidad(contenido), public_dir, generados)
    _emitir("/404.html", contexto_error_404(contenido), public_dir, generados)
    _emitir("/500.html", contexto_error_500(contenido), public_dir, generados)
    _emitir("/sitemap.xml", ("sitemap.xml", contexto_sitemap(service)), public_dir, generados)


def _generar_editorial(
    contenido: ContenidoModel, service: DataService, public_dir: Path, generados: list[Path]
) -> None:
    _emitir("/casos", contexto_listado_casos(contenido, service), public_dir, generados)
    for caso in service.get_casos():
        _emitir(f"/casos/{caso.slug}", contexto_detalle_caso(contenido, service, caso.slug), public_dir, generados)
    _emitir("/guias", contexto_listado_guias(contenido, service), public_dir, generados)
    for guia in service.get_guias():
        _emitir(f"/guias/{guia.slug}", contexto_detalle_guia(contenido, service, guia.slug), public_dir, generados)
    for slug, plantilla in LANDINGS_PLANTILLAS:
        if service.get_landing_campaign(slug):
            _emitir(f"/landing/{slug}", contexto_landing(contenido, service, slug, plantilla), public_dir, generados)


def _generar_cursos(contenido: ContenidoModel, service: DataService, public_dir: Path, generados: list[Path]) -> None:
    _emitir("/cursos", contexto_listado_cursos(contenido, service, mostrar_todos=False), public_dir, generados)
    _emitir(
        "/cursos/todos.html", contexto_listado_cursos(contenido, service, mostrar_todos=True), public_dir, generados
    )
    for instructor_id in service.get_instructores_dict().keys():
        _emitir(
            f"/cursos/instructor/{instructor_id}",
            contexto_instructor(contenido, service, instructor_id),
            public_dir,
            generados,
        )
    for curso in service.get_cursos():
        _emitir(f"/cursos/{curso.slug}", contexto_detalle_curso(contenido, service, curso.slug), public_dir, generados)
        for section in curso.sections:
            for chapter in section.chapters:
                for item in (i for i in chapter.items if i.disponible):
                    _emitir(
                        f"/cursos/{curso.slug}/{item.slug}",
                        contexto_leccion(contenido, service, curso.slug, item.slug),
                        public_dir,
                        generados,
                    )


def _generar_seo(contenido: ContenidoModel, service: DataService, public_dir: Path, generados: list[Path]) -> None:
    geografia = service.get_geografia()
    industrias = service.get_industrias()
    landing_content = service.get_landing_content()
    plantillas_geo = service.get_plantillas_geo()

    for industria_slug, nombre_industria in industrias.industrias.items():
        _emitir(
            f"/industria/{industria_slug}",
            contexto_industria(contenido, service, landing_content, plantillas_geo, industria_slug, nombre_industria),
            public_dir,
            generados,
        )
    for prov_slug, municipios in geografia.get("localidades", {}).items():
        _emitir(
            f"/{prov_slug}",
            contexto_provincia(contenido, service, geografia, plantillas_geo, prov_slug),
            public_dir,
            generados,
        )
        for muni_slug, locs in municipios.items():
            _emitir(
                f"/{prov_slug}/{muni_slug}",
                contexto_municipio(contenido, service, geografia, plantillas_geo, prov_slug, muni_slug),
                public_dir,
                generados,
            )
            for loc_slug in locs.keys():
                _emitir(
                    f"/{prov_slug}/{muni_slug}/{loc_slug}",
                    contexto_localidad(
                        contenido, service, geografia, plantillas_geo, landing_content, prov_slug, muni_slug, loc_slug
                    ),
                    public_dir,
                    generados,
                )


def generar_sitio_publico(
    public_dir: str | Path | None = None,
    data_dir: str | Path | None = None,
    limpiar: bool = True,
) -> list[Path]:
    """Genera todas las páginas estáticas HTML y sitemap.xml en public/."""
    destino_raiz = Path(public_dir or config.PUBLIC_DIR)
    if limpiar and destino_raiz.exists():
        shutil.rmtree(destino_raiz)
    destino_raiz.mkdir(parents=True, exist_ok=True)

    service = crear_data_service(data_dir)
    contenido = service.get_contenido()
    generados: list[Path] = []
    _generar_paginas_base(contenido, service, destino_raiz, generados)
    _generar_editorial(contenido, service, destino_raiz, generados)
    _generar_cursos(contenido, service, destino_raiz, generados)
    _generar_seo(contenido, service, destino_raiz, generados)
    return generados
