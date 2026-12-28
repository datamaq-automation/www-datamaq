"""tests/e2e/test_plantillas_geo.py

Los textos de las páginas de provincia, municipio, localidad e industria viven en
data/seo/plantillas_geo.yaml (AGENTS.md §2b/§3). Estos tests fijan el texto que sale
de cada página contra el que armaban antes las f-strings del código, para demostrar
que la extracción a data/ no cambió una palabra. Los únicos cambios son de nombres:
provincias y municipios con tilde (data/meta/geografia.yaml) y sin repetir el
municipio cuando la localidad se llama igual.
"""

import html
import re
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient  # type: ignore

from src.adapters.seo.presenters.presentador import renderizar_plantilla_geo
from src.application.seo.dtos.seo_dto import PlantillaGeoModel
from src.infrastructure.composicion.content import crear_data_service
from src.infrastructure.fastapi.app import app

MARCA = "DataMaq"
_SERVICIOS = "Monitoreo IoT en tiempo real, auditoría de armónicos IEEE 519"
_POTENCIA = "y optimización de potencia contratada T2/T3"
_ENRE_POT = "(Res. ENRE 303/2025)"
# Copy corto aprobado en D17 (#82) para title y description; H1 y bajada no cambian.
_FP_CORTO = "Auditoría de armónicos IEEE 519, potencia contratada T2/T3 (ENRE 303/2025) y monitoreo IoT"
_TITLE_LOCALIDAD_CORTO = {"parque-industrial-pilar"}


def _esperado_provincia(provincia: str) -> dict[str, str]:
    return {
        "title": f"Datos de producción y telemetría en {provincia} | {MARCA}",
        "description": (
            "Bajada de datos de máquinas y PLC a PC local o ERP,"
            f" retrofit sin parar la línea y calidad eléctrica en {provincia}."
        ),
        "encabezado": f"Adquisición de datos, retrofit y telemetría en {provincia}",
        "bajada": f"Seleccioná tu municipio para ver la cobertura en {provincia}.",
    }


def _esperado_municipio(municipio: str, provincia: str) -> dict[str, str]:
    return {
        "title": f"Datos y retrofit en {municipio}, {provincia} | {MARCA}",
        "description": (
            "Bajada de datos de producción a PC local o ERP,"
            f" retrofit de PLC y auditorías eléctricas en {municipio}, {provincia}."
        ),
        "encabezado": f"Datos de producción y telemetría en {municipio}",
        "bajada": f"Seleccioná tu localidad en {municipio}, {provincia} para ver la cobertura.",
    }


def _esperado_localidad(localidad: str, municipio: str, slug: str = "") -> dict[str, str]:
    # Si la localidad se llama igual que su municipio no se repite ("Tigre", no "Tigre, Tigre").
    lugar = localidad if localidad == municipio else f"{localidad}, {municipio}"
    return {
        "title": (
            f"Datos y retrofit IoT en {localidad} | {MARCA}"
            if slug in _TITLE_LOCALIDAD_CORTO
            else f"Datos y telemetría en {localidad} | {MARCA}"
        ),
        "description": (
            "Bajada de datos de máquinas y PLC a PC local o ERP,"
            f" retrofit sin parada de línea y calidad de red en {localidad}."
        ),
        "encabezado": f"Datos de producción y telemetría en {localidad}",
        "bajada": (
            "Adquisición de datos de máquinas (contadores, marcha/parada) a PC local o ERP"
            f" sin cambiar PLC, y auditorías IEEE 519 / CSC en {lugar}."
        ),
    }


# Industrias del foco comercial (decisions/2026-12-10_foco-electronica-industrial-grafica-papelera.md):
# tienen textos propios por slug en data/seo/plantillas_industria.yaml.
_FOCO_COMERCIAL = {
    "grafica": {
        "title": f"Electrónica industrial gráfica en GBA Norte | {MARCA}",
        "description": (
            "Retrofit y automatización de offset, flexografía, hornos, guillotinas y troqueladoras;"
            " montaje y reparación de electrónica en plantas gráficas de GBA Norte."
        ),
        "encabezado": "Electrónica industrial y automatización para plantas gráficas",
        "bajada": (
            "Retrofit y automatización de máquinas, instalación y montaje, reparación de electrónica"
            " e investigación de maquinaria en el exterior para plantas gráficas de GBA Norte."
            " La evaluación inicial es en línea."
        ),
    },
    "papelera": {
        "title": f"Electrónica industrial papelera en GBA Norte | {MARCA}",
        "description": (
            "Retrofit y automatización de corrugadoras, rebobinadoras y confeccionadoras;"
            " montaje y reparación de electrónica en plantas papeleras de GBA Norte."
        ),
        "encabezado": "Electrónica industrial y automatización para plantas papeleras y cartoneras",
        "bajada": (
            "Retrofit y automatización de máquinas, instalación y montaje, reparación de electrónica"
            " e investigación de maquinaria en el exterior para plantas papeleras y cartoneras de GBA Norte."
            " La evaluación inicial es en línea."
        ),
    },
}


def _esperado_industria(industria: str, slug: str = "") -> dict[str, str]:
    if slug in _FOCO_COMERCIAL:
        return _FOCO_COMERCIAL[slug]
    return {
        "title": (
            f"Telemetría y calidad eléctrica en energía | {MARCA}"
            if slug == "energia"
            else f"Datos y retrofit para {industria} | {MARCA}"
        ),
        "description": (
            "Bajada de datos de máquinas a PC local o ERP, retrofit sin cambiar PLC"
            f" y calidad eléctrica IEEE 519 para {industria}."
        ),
        "encabezado": f"Datos de producción, retrofit y telemetría para {industria}",
        "bajada": (
            "Adquisición de datos de máquinas y PLC hacia PC local o ERP, retrofit IoT"
            f" sin parar la línea y auditorías de calidad de energía (IEEE 519) para la {industria}."
        ),
    }


# Nombres con tilde esperados (data/meta/geografia.yaml → nombres).
NOMBRES_PROVINCIAS = {"buenos-aires": "Buenos Aires"}
NOMBRES_MUNICIPIOS = {
    "escobar": "Escobar",
    "tigre": "Tigre",
    "pilar": "Pilar",
    "campana": "Campana",
    "san-martin": "San Martín",
}


def _casos() -> list[tuple[str, dict[str, str]]]:
    """(ruta, textos esperados) para todas las páginas generadas del sitio."""
    service = crear_data_service()
    casos: list[tuple[str, dict[str, str]]] = []
    localidades: dict[str, Any] = service.get_geografia()["localidades"]
    for prov_slug, municipios in localidades.items():
        provincia = NOMBRES_PROVINCIAS[prov_slug]
        casos.append((f"/{prov_slug}", _esperado_provincia(provincia)))
        for mun_slug, locs in municipios.items():
            municipio = NOMBRES_MUNICIPIOS[mun_slug]
            casos.append((f"/{prov_slug}/{mun_slug}", _esperado_municipio(municipio, provincia)))
            for loc_slug, loc_nombre in locs.items():
                casos.append(
                    (f"/{prov_slug}/{mun_slug}/{loc_slug}", _esperado_localidad(loc_nombre, municipio, loc_slug))
                )
    for ind_slug, ind_nombre in service.get_industrias().industrias.items():
        casos.append((f"/industria/{ind_slug}", _esperado_industria(ind_nombre, ind_slug)))
    return casos


CASOS = _casos()


def test_cubre_todas_las_paginas_generadas() -> None:
    # 1 provincia + 5 municipios + 10 localidades + 7 industrias
    assert len(CASOS) == 23


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize(("ruta", "esperado"), CASOS, ids=[c[0] for c in CASOS])
async def test_pagina_muestra_el_texto_de_la_plantilla(ruta: str, esperado: dict[str, str]) -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        r = await ac.get(ruta)
    assert r.status_code == 200
    pagina = html.unescape(str(r.text))
    title = re.search(r"<title>(.*?)</title>", pagina, re.S)
    assert title is not None
    assert title.group(1).strip() == esperado["title"]
    assert f"<meta name='description' content='{esperado['description']}'>" in pagina
    assert esperado["encabezado"] in pagina
    assert esperado["bajada"] in pagina


def test_renderizar_plantilla_completa_los_cuatro_campos() -> None:
    plantilla = PlantillaGeoModel(
        title="T {lugar} | {marca}", description="D {lugar}", encabezado="E {lugar}", bajada="B {lugar}"
    )
    assert renderizar_plantilla_geo(plantilla, lugar="Garín", marca="M") == {
        "title": "T Garín | M",
        "description": "D Garín",
        "encabezado": "E Garín",
        "bajada": "B Garín",
    }


def test_plantillas_geo_cargan_desde_data() -> None:
    plantillas = crear_data_service().get_plantillas_geo()
    for tipo in ("provincia", "municipio", "localidad", "industria"):
        plantilla: PlantillaGeoModel = getattr(plantillas, tipo)
        assert "{marca}" in plantilla.title


def test_nombre_geo_usa_data_y_cae_al_slug() -> None:
    from src.adapters.seo.presenters.presentador import nombre_geo

    geografia: dict[str, Any] = {"nombres": {"municipios": {"san-martin": "San Martín"}}}
    assert nombre_geo(geografia, "municipios", "san-martin") == "San Martín"
    assert nombre_geo(geografia, "municipios", "tres-de-febrero") == "Tres De Febrero"
    assert nombre_geo({}, "provincias", "buenos-aires") == "Buenos Aires"


@pytest.mark.parametrize(
    ("localidad", "municipio", "esperado"),
    [("Garín", "Escobar", "Garín, Escobar"), ("Tigre", "Tigre", "Tigre")],
)
def test_localidad_y_municipio(localidad: str, municipio: str, esperado: str) -> None:
    from src.adapters.seo.presenters.presentador import localidad_y_municipio

    assert localidad_y_municipio(localidad, municipio) == esperado


def test_todos_los_municipios_tienen_nombre_en_data() -> None:
    geografia = crear_data_service().get_geografia()
    municipios = {m for prov in geografia["localidades"].values() for m in prov}
    assert municipios <= set(geografia["nombres"]["municipios"])


def test_industria_en_archivo_propio() -> None:
    """Industria no vive en plantillas_geo.yaml: su lastmod no depende de las páginas geo (#107)."""
    import yaml

    with open("data/seo/plantillas_geo.yaml", encoding="utf-8") as f:
        geo: dict[str, Any] = yaml.safe_load(f)
    with open("data/seo/plantillas_industria.yaml", encoding="utf-8") as f:
        industria: dict[str, Any] = yaml.safe_load(f)
    assert "industria" not in geo
    assert set(industria) == {"industria"}
    assert crear_data_service().get_plantillas_geo().industria.title == industria["industria"]["title"]


def test_renderizar_plantilla_geo_con_sobreescrituras_slug() -> None:
    """Verifica que renderizar_plantilla_geo soporte bajada_por_slug y description_por_slug (C-19)."""
    plantilla = PlantillaGeoModel(
        title="Calidad de energía en {localidad} | {marca}",
        description="General description en {localidad}.",
        encabezado="Encabezado {localidad}",
        bajada="Bajada general ENRE en {localidad}.",
        title_por_slug={"zarate": "Calidad de energía en {localidad} (Cooperativa) | {marca}"},
        bajada_por_slug={"zarate": "Monitoreo IoT bajo régimen cooperativo y marco OCEBA en {localidad}."},
        description_por_slug={"zarate": "Telemetría pericial en área de Cooperativa {localidad}."},
    )
    # Render para slug sin sobreescritura
    general = renderizar_plantilla_geo(plantilla, slug="pilar", localidad="Pilar", marca="DataMaq")
    assert general["title"] == "Calidad de energía en Pilar | DataMaq"
    assert general["bajada"] == "Bajada general ENRE en Pilar."
    assert general["description"] == "General description en Pilar."

    # Render para slug con sobreescritura (distrito cooperativo)
    coop = renderizar_plantilla_geo(plantilla, slug="zarate", localidad="Zárate", marca="DataMaq")
    assert coop["title"] == "Calidad de energía en Zárate (Cooperativa) | DataMaq"
    assert coop["bajada"] == "Monitoreo IoT bajo régimen cooperativo y marco OCEBA en Zárate."
    assert coop["description"] == "Telemetría pericial en área de Cooperativa Zárate."
