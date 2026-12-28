"""tests/e2e/test_sitemap_lastmod.py — lastmod real por URL del sitemap (issue #107)."""

import re
import subprocess
from datetime import date
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.composicion.content import crear_data_service
from src.infrastructure.fastapi.app import app
from src.infrastructure.plantillas import lastmod
from src.infrastructure.plantillas.lastmod import parsear_git_log, ultima_fecha
from src.infrastructure.plantillas.motor import renderizar, ruta_archivo_publico
from src.infrastructure.plantillas.sitemap import contexto_sitemap
from src.infrastructure.settings.config import config
from tests.unit.soporte.sitemap_datos import rutas_del_sitemap

LOG = (
    "\x002026-11-28\n\ndata/core/guias/a/guia.yaml\ndata/meta/geografia.yaml\n"
    "\x002026-10-05\n\ndata/core/guias/a/guia.yaml\ndata/core/guias/b/guia.yaml\n"
    "\x002026-09-01\n\ndata/core/guias/b/contenido.md\n"
)


def test_parsear_git_log_toma_la_fecha_mas_reciente_de_cada_archivo() -> None:
    assert parsear_git_log(LOG) == {
        "data/core/guias/a/guia.yaml": "2026-11-28",
        "data/meta/geografia.yaml": "2026-11-28",
        "data/core/guias/b/guia.yaml": "2026-10-05",
        "data/core/guias/b/contenido.md": "2026-09-01",
    }


def test_ultima_fecha_por_carpeta_y_por_archivo() -> None:
    fechas = parsear_git_log(LOG)
    assert ultima_fecha(fechas, ["data/core/guias/b"]) == "2026-10-05"
    assert ultima_fecha(fechas, ["data/core/guias/b/contenido.md"]) == "2026-09-01"
    assert ultima_fecha(fechas, ["data/core/guias/a/", "data/core/guias/b"]) == "2026-11-28"
    # Un prefijo no debe coincidir con otra carpeta que empieza igual.
    assert ultima_fecha(fechas, ["data/core/guias/"]) == "2026-11-28"
    assert ultima_fecha(fechas, ["data/core/guia"]) is None
    assert ultima_fecha({}, ["data/meta/geografia.yaml"]) is None


def test_sin_git_devuelve_vacio(monkeypatch: pytest.MonkeyPatch) -> None:
    def _falla(*args: object, **kwargs: object) -> None:
        raise FileNotFoundError(f"git no disponible: {args} {kwargs}")

    monkeypatch.setattr(subprocess, "run", _falla)
    lastmod.fechas_por_archivo.cache_clear()
    try:
        assert lastmod.fechas_por_archivo() == {}
    finally:
        lastmod.fechas_por_archivo.cache_clear()


def test_sin_binario_git_en_path_devuelve_vacio(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lastmod.shutil, "which", lambda _cmd: None)
    lastmod.fechas_por_archivo.cache_clear()
    try:
        assert lastmod.fechas_por_archivo() == {}
    finally:
        lastmod.fechas_por_archivo.cache_clear()


async def _sitemap() -> list[tuple[str, str | None]]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        xml = (await ac.get("/sitemap.xml")).text
    entradas: list[tuple[str, str | None]] = []
    for bloque in re.findall(r"<url>(.*?)</url>", xml, re.S):
        loc = re.search(r"<loc>(.*?)</loc>", bloque)
        fecha = re.search(r"<lastmod>(.*?)</lastmod>", bloque)
        assert loc
        entradas.append((loc.group(1), fecha.group(1) if fecha else None))
    return entradas


@pytest.mark.asyncio  # type: ignore
async def test_cada_url_del_sitemap_tiene_lastmod_valido_del_historial() -> None:
    """En un checkout con git, toda URL resuelve sus fuentes en data/ a una fecha real."""
    lastmod.fechas_por_archivo.cache_clear()
    entradas = await _sitemap()
    assert len(entradas) == len(rutas_del_sitemap())
    sin_fecha = [loc for loc, fecha in entradas if fecha is None]
    assert not sin_fecha, sin_fecha
    for loc, fecha in entradas:
        assert fecha is not None
        assert date.fromisoformat(fecha) <= date.today(), loc


@pytest.mark.asyncio  # type: ignore
async def test_sin_historial_el_sitemap_omite_lastmod(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Sin git no se inventa una fecha: <lastmod> es opcional en el protocolo de sitemaps."""

    def _sin_historial(raiz: str = ".", ignorados: frozenset[str] = frozenset()) -> dict[str, str]:
        return {}

    monkeypatch.setattr(lastmod, "fechas_por_archivo", _sin_historial)
    destino = ruta_archivo_publico("/sitemap.xml", public_dir=tmp_path)
    destino.write_text(
        renderizar("sitemap.xml", contexto_sitemap(crear_data_service(data_dir=config.DATA_DIR))), encoding="utf-8"
    )
    monkeypatch.setattr(config, "PUBLIC_DIR", str(tmp_path))
    entradas = await _sitemap()
    assert len(entradas) == len(rutas_del_sitemap())
    assert all(fecha is None for _, fecha in entradas)


# --- Commits que no cuentan para el lastmod (metadatos, formato) -------------

H_META = "a" * 40
H_REAL = "b" * 40
LOG_CON_HASH = (
    f"\x00{H_META}\x1f2026-11-28\x1f\n\ndata/core/guias/a/guia.yaml\n"
    f"\x00{'c' * 40}\x1f2026-11-20\x1fignorar\n\ndata/core/guias/b/guia.yaml\n"
    f"\x00{H_REAL}\x1f2026-10-05\x1f\n\ndata/core/guias/a/guia.yaml\ndata/core/guias/b/guia.yaml\n"
)


def test_commit_listado_como_ignorado_no_cuenta() -> None:
    fechas = parsear_git_log(LOG_CON_HASH, frozenset({H_META}))
    assert fechas["data/core/guias/a/guia.yaml"] == "2026-10-05"


def test_trailer_ignorar_no_cuenta_aunque_no_este_listado() -> None:
    fechas = parsear_git_log(LOG_CON_HASH)
    assert fechas["data/core/guias/a/guia.yaml"] == "2026-11-28"
    assert fechas["data/core/guias/b/guia.yaml"] == "2026-10-05"


def test_trailer_se_lee_del_historial_real() -> None:
    """El formato de git log incluye el trailer Sitemap-Lastmod (git >= 2.22)."""
    assert "trailers:key=Sitemap-Lastmod" in lastmod._FORMATO  # pyright: ignore[reportPrivateUsage]


def test_lista_de_commits_ignorados_es_valida() -> None:
    from src.infrastructure.composicion.content import crear_data_service

    ignorados = crear_data_service().get_commits_ignorados_lastmod()
    assert "2bedbb79503b189e6a6baa51f8afae4ded598405" in ignorados
    assert all(len(h) == 40 for h in ignorados)
