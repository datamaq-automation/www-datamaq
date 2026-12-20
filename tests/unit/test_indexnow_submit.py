"""tests/unit/test_indexnow_submit.py — scripts/indexnow_submit.py con la red mockeada (issue #261).

Nada de estos tests llama a IndexNow ni al sitio: urllib.request.urlopen se reemplaza por un doble.
"""

import json
import urllib.error
import urllib.request
from collections.abc import Iterator
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from scripts.indexnow_submit import (
    ENDPOINT,
    HOST,
    cargar_clave,
    construir_payload,
    main,
    urls_desde_sitemap,
    validar_urls,
)

CLAVE = "3da6b01dce2975c9538587ee75ee6044"

SITEMAP = """<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>https://datamaq.com.ar/landing/control-demanda</loc><lastmod>2026-12-20</lastmod></url>
  <url><loc>https://datamaq.com.ar/landing/factor-potencia</loc><lastmod>2026-12-14</lastmod></url>
  <url><loc>https://datamaq.com.ar/contact</loc></url>
  <url><loc>https://datamaq.com.ar/privacidad</loc><lastmod>2026-12-21T10:00:00+00:00</lastmod></url>
</urlset>
"""


def sitemap_de_prueba(_url: str) -> str:
    return SITEMAP


class RespuestaDoble:
    def __init__(self, status: int) -> None:
        self.status = status

    def __enter__(self) -> "RespuestaDoble":
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def read(self) -> bytes:
        return b""


class RedEspia:
    """Reemplaza urlopen: registra cada llamada y devuelve el código indicado."""

    def __init__(self, codigo: int = 200) -> None:
        self.codigo = codigo
        self.llamadas: list[urllib.request.Request] = []

    def __call__(self, pedido: Any, timeout: float | None = None) -> RespuestaDoble:
        if isinstance(pedido, str):
            raise AssertionError("no debía descargarse nada en este test")
        self.llamadas.append(pedido)
        if self.codigo >= 400:
            raise urllib.error.HTTPError(ENDPOINT, self.codigo, "error", None, None)  # type: ignore[arg-type]
        return RespuestaDoble(self.codigo)


@pytest.fixture
def red(monkeypatch: pytest.MonkeyPatch) -> Iterator[RedEspia]:
    espia = RedEspia()
    monkeypatch.setattr(urllib.request, "urlopen", espia)
    yield espia


def test_dry_run_es_el_default_y_no_toca_la_red(red: RedEspia, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["https://datamaq.com.ar/landing/control-demanda"]) == 0
    assert red.llamadas == []
    salida = capsys.readouterr().out
    assert "nada se envió" in salida
    assert "https://datamaq.com.ar/landing/control-demanda" in salida


def test_enviar_hace_un_solo_post_con_el_payload_de_indexnow(red: RedEspia) -> None:
    assert main(["https://datamaq.com.ar/contact", "--enviar"]) == 0
    assert len(red.llamadas) == 1
    pedido = red.llamadas[0]
    assert pedido.get_method() == "POST"
    assert pedido.full_url == ENDPOINT
    crudo: bytes = pedido.data if isinstance(pedido.data, bytes) else b"{}"
    cuerpo: dict[str, Any] = json.loads(crudo.decode("utf-8"))
    clave = cargar_clave()
    assert cuerpo == {
        "host": HOST,
        "key": clave,
        "keyLocation": f"https://{HOST}/{clave}.txt",
        "urlList": ["https://datamaq.com.ar/contact"],
    }


def test_error_http_no_reintenta_y_devuelve_1(red: RedEspia) -> None:
    red.codigo = 429
    assert main(["https://datamaq.com.ar/contact", "--enviar"]) == 1
    assert len(red.llamadas) == 1


def test_rechaza_urls_de_otro_host_sin_llamar_a_la_red(red: RedEspia) -> None:
    assert main(["https://otro-sitio.com/x", "--enviar"]) == 2
    assert red.llamadas == []


def test_rechaza_http_sin_tls(red: RedEspia) -> None:
    assert main(["http://datamaq.com.ar/contact", "--enviar"]) == 2
    assert red.llamadas == []


def test_exige_una_fuente_de_urls() -> None:
    assert main([]) == 2


def test_no_mezcla_urls_con_desde_sitemap() -> None:
    assert main(["https://datamaq.com.ar/contact", "--desde-sitemap", "--desde-fecha", "2026-12-20"]) == 2


def test_desde_sitemap_exige_fecha() -> None:
    assert main(["--desde-sitemap"]) == 2


def test_enviar_y_dry_run_son_excluyentes() -> None:
    assert main(["https://datamaq.com.ar/contact", "--enviar", "--dry-run"]) == 2


def test_desde_sitemap_toma_las_loc_con_lastmod_desde_la_fecha() -> None:
    urls = urls_desde_sitemap(SITEMAP, date(2026, 12, 20))
    assert urls == [
        "https://datamaq.com.ar/landing/control-demanda",
        "https://datamaq.com.ar/privacidad",
    ]


def test_desde_sitemap_descarga_el_sitemap_y_no_envia_sin_enviar(
    monkeypatch: pytest.MonkeyPatch, red: RedEspia, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("scripts.indexnow_submit.descargar_sitemap", sitemap_de_prueba)
    assert main(["--desde-sitemap", "--desde-fecha", "2026-12-20"]) == 0
    assert red.llamadas == []
    assert "Dry-run: 2 URL(s)" in capsys.readouterr().out


def test_sin_urls_que_cumplan_no_envia_nada(
    monkeypatch: pytest.MonkeyPatch, red: RedEspia, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("scripts.indexnow_submit.descargar_sitemap", sitemap_de_prueba)
    assert main(["--desde-sitemap", "--desde-fecha", "2030-01-01", "--enviar"]) == 0
    assert red.llamadas == []
    assert "Nada que enviar" in capsys.readouterr().out


def test_validar_urls_quita_duplicados_y_mantiene_el_orden() -> None:
    entrada = ["https://datamaq.com.ar/a", "https://datamaq.com.ar/b", "https://datamaq.com.ar/a"]
    assert validar_urls(entrada) == ["https://datamaq.com.ar/a", "https://datamaq.com.ar/b"]


def test_validar_urls_rechaza_otro_host() -> None:
    with pytest.raises(ValueError, match="fuera de https"):
        validar_urls(["https://datamaq.com.ar/a", "https://www.otro.com/b"])


def test_construir_payload_rechaza_mas_de_10000() -> None:
    urls = [f"https://datamaq.com.ar/{i}" for i in range(10_001)]
    with pytest.raises(ValueError, match="hasta 10000"):
        construir_payload(urls, CLAVE)


def test_cargar_clave_rechaza_formato_invalido(tmp_path: Path) -> None:
    ruta = tmp_path / "indexnow.yaml"
    ruta.write_text('key: "no-es-hex"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="32 caracteres hexadecimales"):
        cargar_clave(ruta)


def test_la_clave_del_repo_es_valida_y_unica_en_el_yaml() -> None:
    clave = cargar_clave()
    assert len(clave) == 32
    assert clave == CLAVE
