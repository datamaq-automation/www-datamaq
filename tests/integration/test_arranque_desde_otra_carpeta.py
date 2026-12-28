"""tests/integration/test_arranque_desde_otra_carpeta.py — El .env se busca en el proyecto, no en la carpeta actual."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from src.infrastructure.settings.config import Settings
from tests.test_architecture import find_project_root

ORDENES = {
    "configuracion": ["-c", "from src.infrastructure.settings.config import config; print(config.ENVIRONMENT)"],
    "anonimizar": ["-m", "src.infrastructure.cli.anonimizar_leads", "--dry-run"],
    "convertida": ["-m", "src.infrastructure.cli.marcar_convertida", "--help"],
    "precios": ["-m", "src.infrastructure.cli.cargar_precios", "--help"],
}


@pytest.fixture
def proyecto(tmp_path: Path) -> Path:
    """Copia del código con su propio .env: la prueba no lee ni escribe el de quien la ejecuta."""
    origen, copia = find_project_root(), tmp_path / "proyecto"
    for carpeta in ("src", "alembic"):
        shutil.copytree(origen / carpeta, copia / carpeta, ignore=shutil.ignore_patterns("__pycache__"))
    for archivo in ("alembic.ini", "scripts/purge_cloudflare.py"):
        (copia / archivo).parent.mkdir(exist_ok=True)
        shutil.copy(origen / archivo, copia / archivo)
    (copia / ".env").write_text(
        "ENVIRONMENT=staging\n"
        f"DATABASE_URL=sqlite+aiosqlite:///{tmp_path}/prueba.db\n"
        "TURNSTILE_SITE_KEY=0x4AAAAAAAsitiodeprueba\n"
        "TURNSTILE_SECRET_KEY=0x4AAAAAAAsecretodeprueba\n"
        "CF_ZONE_ID=zona-de-prueba\n",
        encoding="utf-8",
    )
    return copia


def _correr(proyecto: Path, *orden: str, con_ruta: bool = True, **variables: str) -> str:
    otra = proyecto.parent / "otra"
    otra.mkdir(exist_ok=True)
    ajenas = {*Settings.model_fields, "PYTHONPATH", "CF_ZONE_ID", "CF_API_TOKEN"}
    entorno = {k: v for k, v in os.environ.items() if k not in ajenas}
    entorno.update(variables)
    if con_ruta:
        entorno["PYTHONPATH"] = str(proyecto)
    res = subprocess.run(  # noqa: S603  # argumentos fijos de la prueba, sin shell
        [sys.executable, *orden], cwd=otra, env=entorno, capture_output=True, text=True, timeout=60, check=False
    )
    assert res.returncode == 0, res.stderr[-1500:]
    return res.stdout + res.stderr


def _migrar(proyecto: Path) -> None:
    _correr(proyecto, "-m", "alembic", "-c", str(proyecto / "alembic.ini"), "upgrade", "head", con_ruta=False)


@pytest.mark.parametrize("nombre", ORDENES)
def test_las_ordenes_encuentran_el_env(proyecto: Path, nombre: str) -> None:
    if nombre == "anonimizar":
        _migrar(proyecto)
    salida = _correr(proyecto, *ORDENES[nombre])
    if nombre == "configuracion":
        assert salida.strip() == "staging"


def test_las_variables_del_entorno_ganan_al_archivo(proyecto: Path) -> None:
    """systemd ya carga las suyas (EnvironmentFile): el .env solo completa las que faltan."""
    orden = "from src.infrastructure.settings.config import config as c; print(c.ENVIRONMENT, c.TURNSTILE_SITE_KEY)"
    assert _correr(proyecto, "-c", orden, ENVIRONMENT="production").split() == ["production", "0x4AAAAAAAsitiodeprueba"]


def test_alembic_migra_desde_otra_carpeta(proyecto: Path) -> None:
    """Sin PYTHONPATH: alembic.ini agrega la carpeta del proyecto."""
    _migrar(proyecto)
    assert (proyecto.parent / "prueba.db").is_file()


def test_una_base_sqlite_relativa_es_la_del_proyecto(proyecto: Path) -> None:
    """La de .env.example: con una carpeta data/ en el lugar actual, se creaba otra base sin avisar."""
    (proyecto / "data").mkdir()
    ajena = proyecto.parent / "otra" / "data"
    ajena.mkdir(parents=True)
    env = proyecto / ".env"
    texto = env.read_text(encoding="utf-8").replace("ENVIRONMENT=staging", "ENVIRONMENT=development")
    env.write_text(texto.replace(f"///{proyecto.parent}/prueba.db", "///data/leads.db"), encoding="utf-8")
    _migrar(proyecto)
    assert (proyecto / "data" / "leads.db").is_file()
    assert not list(ajena.iterdir())


def test_la_purga_de_cloudflare_encuentra_el_env(proyecto: Path) -> None:
    orden = "import os, runpy, sys; runpy.run_path(sys.argv[1]); print(os.environ.get('CF_ZONE_ID'))"
    assert "zona-de-prueba" in _correr(proyecto, "-c", orden, str(proyecto / "scripts/purge_cloudflare.py"))
