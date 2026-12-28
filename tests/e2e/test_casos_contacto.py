"""tests/e2e/test_casos_contacto.py — Consulta en los casos y esquema de la serie (datamaq#264)."""

import logging
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
import yaml
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from src.application.content.dtos.content_dto import CAMPOS_SERIE, CasoModel
from src.application.content.use_cases.data_service import DataService
from src.domain.content.ports import DatosGateway, HtmlGateway
from src.infrastructure.composicion.content import crear_data_service
from src.infrastructure.fastapi.app import app
from src.infrastructure.fastapi.dependencies import get_cursos_service
from src.infrastructure.plantillas.generador import generar_sitio_publico
from src.infrastructure.settings.config import config

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures" / "casos"
FIXTURE = FIXTURES / "reemplazo-de-prueba" / "caso.yaml"
SLUG_PRUEBA = "reemplazo-de-prueba"
SLUG = "cooperativa-empaques-eficiencia-vision-40"


def _datos() -> dict[str, Any]:
    return yaml.safe_load(FIXTURE.read_text(encoding="utf-8"))


@pytest.fixture
def con_caso_de_serie(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    orig_init = DataService.__init__

    def fake_init(self: DataService, datos: DatosGateway, html: HtmlGateway) -> None:
        orig_init(self, datos, html)
        self.cases_dir = str(FIXTURES)

    monkeypatch.setattr(DataService, "__init__", fake_init)
    servicio = crear_data_service()
    app.dependency_overrides[get_cursos_service] = lambda: servicio
    monkeypatch.setattr(config, "PUBLIC_DIR", str(tmp_path))
    generar_sitio_publico(public_dir=tmp_path)
    yield
    app.dependency_overrides.pop(get_cursos_service)


async def _get(ruta: str) -> str:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        respuesta = await ac.get(ruta)
    assert respuesta.status_code == 200, ruta
    return respuesta.text


@pytest.mark.asyncio  # type: ignore
async def test_el_detalle_de_un_caso_tiene_formulario_y_whatsapp() -> None:
    html = await _get(f"/casos/{SLUG}")

    assert f'data-lead-source="caso_{SLUG}"' in html
    assert 'data-lead-event="generate_lead_caso"' in html
    assert f'data-lead-event-label="form_caso_{SLUG}"' in html
    assert 'data-component="contact-form"' in html
    assert 'data-cta="botón flotante"' in html
    assert 'href="#consulta"' in html


@pytest.mark.asyncio  # type: ignore
async def test_el_listado_tiene_whatsapp() -> None:
    assert 'data-cta="botón flotante"' in await _get("/casos")


@pytest.mark.asyncio  # type: ignore
async def test_un_caso_de_la_serie_muestra_todos_sus_campos(con_caso_de_serie: None) -> None:
    html = await _get("/casos/reemplazo-de-prueba")
    datos = _datos()

    for campo in CAMPOS_SERIE:
        if campo != "industria":
            assert datos[campo] in html, campo
    assert 'alt="Texto alternativo de prueba"' in html
    assert "TechArticle" in html and "BreadcrumbList" in html
    assert "El problema" not in html
    assert "/casos/reemplazo-de-prueba" in await _get("/sitemap.xml")


@pytest.mark.parametrize("campo", [*CAMPOS_SERIE, "fotos"])
def test_un_caso_de_la_serie_incompleto_no_valida(campo: str) -> None:
    datos = _datos()
    del datos[campo]

    with pytest.raises(ValidationError, match=campo):
        CasoModel.model_validate(datos)


def test_un_caso_sin_serie_sigue_exigiendo_problema_y_solucion() -> None:
    datos = _datos()
    del datos["serie"]

    with pytest.raises(ValidationError, match="problem, solution"):
        CasoModel.model_validate(datos)


@pytest.mark.asyncio  # type: ignore
async def test_un_caso_invalido_no_tira_la_seccion(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    orig_init = DataService.__init__

    def fake_init(self: DataService, datos: DatosGateway, html: HtmlGateway) -> None:
        orig_init(self, datos, html)
        self.cases_dir = str(FIXTURES)

    monkeypatch.setattr(DataService, "__init__", fake_init)
    monkeypatch.setattr(config, "PUBLIC_DIR", str(tmp_path))
    with caplog.at_level(logging.ERROR):
        generar_sitio_publico(public_dir=tmp_path)
        listado = await _get("/casos")

    assert "/casos/reemplazo-de-prueba" in listado
    assert "Caso incompleto de prueba" not in listado
    assert "slug=reemplazo-incompleto" in caplog.text
    assert "faltan campos" in caplog.text
    assert "Valor que no debe llegar al log" not in caplog.text


def test_todos_los_casos_publicados_cargan() -> None:
    """Como el cargador saltea los inválidos, se comprueba que no falte ninguno de data/."""
    carpetas = [p.parent.name for p in Path("data/core/casos").glob("*/caso.yaml")]

    assert len(crear_data_service().get_casos()) == len(carpetas)


@pytest.mark.asyncio  # type: ignore
async def test_la_factura_solo_se_ofrece_fuera_de_la_serie(con_caso_de_serie: None) -> None:
    serie = await _get("/casos/reemplazo-de-prueba")

    assert 'data-component="contact-form"' in serie
    assert "foto factura whatsapp" not in serie
    assert "foto factura whatsapp" in await _get("/landing/electronica-industrial-grafica-papelera")


@pytest.mark.asyncio  # type: ignore
async def test_un_caso_sin_serie_conserva_el_enlace_de_la_factura() -> None:
    assert "foto factura whatsapp" in await _get(f"/casos/{SLUG}")


@pytest.mark.parametrize("marcador", ["[DATO DEL DUEÑO]", "[POR CONFIRMAR]", "[CONFIRMAR]", "TODO"])
@pytest.mark.parametrize("campo", ["sintoma", "title", "fotos.0.alt"])
def test_un_marcador_de_dato_faltante_no_valida(campo: str, marcador: str) -> None:
    datos = _datos()
    if campo == "fotos.0.alt":
        datos["fotos"][0]["alt"] = f"Foto {marcador}"
    else:
        datos[campo] = f"Texto {marcador}"

    with pytest.raises(ValidationError, match=f"{SLUG_PRUEBA}: datos sin completar en: {campo}"):
        CasoModel.model_validate(datos)


def test_todo_como_palabra_comun_es_valido() -> None:
    datos = _datos()
    datos["sintoma"] = "Todo el método quedó documentado."

    assert CasoModel.model_validate(datos).sintoma
