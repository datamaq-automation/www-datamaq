"""tests/integration/test_precios_base.py — Migración, repositorio y comando de precios. Importes inventados."""

import asyncio
import sqlite3
from datetime import date
from pathlib import Path

import pytest
from alembic.config import Config

from alembic import command
from src.application.precios.use_cases.cargar_lista import COLUMNAS
from src.domain.precios.entities import RespuestaPrecio
from src.infrastructure.cli import cargar_precios
from src.infrastructure.composicion.leads import cerrar_persistencia
from src.infrastructure.composicion.precios import crear_consultar_precio
from src.infrastructure.persistence.models.precios import PrecioVentaModel
from src.infrastructure.settings.config import config

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
ANTERIOR = "c9f1a3d7e2b5"


@pytest.fixture
def alembic_cfg(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Config:
    asyncio.run(cerrar_persistencia())
    monkeypatch.setattr(config, "DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'precios.db'}")
    cfg = Config()
    cfg.set_main_option("script_location", str(REPO_ROOT / "alembic"))
    command.upgrade(cfg, "head")
    return cfg


def _filas(tmp_path: Path, sql: str) -> list[tuple[object, ...]]:
    with sqlite3.connect(tmp_path / "precios.db") as conexion:
        return conexion.execute(sql).fetchall()


def _lista(tmp_path: Path, *filas: str) -> str:
    archivo = tmp_path / "lista.csv"
    archivo.write_text("\n".join([",".join(COLUMNAS), *filas]), encoding="utf-8")
    return str(archivo)


def _consultar(fecha: date) -> RespuestaPrecio:
    async def correr() -> RespuestaPrecio:
        try:
            return await crear_consultar_precio().ejecutar("item-prueba", fecha)
        finally:
            await cerrar_persistencia()

    return asyncio.run(correr())


def test_la_migracion_coincide_con_el_modelo_y_se_revierte(alembic_cfg: Config, tmp_path: Path) -> None:
    reales = {fila[1]: bool(fila[3]) for fila in _filas(tmp_path, "PRAGMA table_info(precios_venta)")}
    assert reales == {columna.name: not columna.nullable for columna in PrecioVentaModel.__table__.columns}
    command.downgrade(alembic_cfg, ANTERIOR)
    assert _filas(tmp_path, "PRAGMA table_info(precios_venta)") == []


@pytest.mark.usefixtures("alembic_cfg")
def test_el_comando_simula_guarda_y_conserva_el_precio_anterior(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    primera = _lista(tmp_path, "item-prueba,Ítem inventado,unidad,111.11,2030-01-01,,si")
    assert cargar_precios.main([primera, "--autor", "Prueba"]) == 0
    assert "no se guardó nada" in capsys.readouterr().out
    assert _filas(tmp_path, "SELECT * FROM precios_venta") == []

    assert cargar_precios.main([primera, "--autor", "Prueba", "--aplicar"]) == 0
    segunda = _lista(tmp_path, "item-prueba,Ítem inventado,unidad,222.22,2030-02-01,,si")
    assert cargar_precios.main([segunda, "--autor", "Prueba", "--aplicar"]) == 0
    assert "$111,11 -> $222,22" in capsys.readouterr().out

    assert _consultar(date(2030, 1, 15)).texto == "$111,11 por unidad"
    assert _consultar(date(2030, 2, 15)).texto == "$222,22 por unidad"


@pytest.mark.usefixtures("alembic_cfg")
def test_una_lista_con_un_costo_no_se_carga(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    archivo = tmp_path / "mala.csv"
    archivo.write_text("codigo,costo\nitem-prueba,1", encoding="utf-8")
    assert cargar_precios.main([str(archivo), "--autor", "Prueba", "--aplicar"]) == 1
    assert "No se cargó nada" in capsys.readouterr().err
    assert _filas(tmp_path, "SELECT * FROM precios_venta") == []
