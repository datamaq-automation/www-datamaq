"""tests/integration/test_lead_repository_engine.py — Tests de regresión para la configuración del engine SQLAlchemy de leads.

Cubre el bug de `pool_pre_ping` + `aiomysql`: el `do_ping` síncrono de SQLAlchemy
llama `ping()` sin `reconnect`, argumento posicional que exige el adaptador async
de aiomysql, rompiendo el segundo checkout del pool de conexiones.
"""

import sqlite3
from collections.abc import Generator
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.domain.leads.entities import Lead
from src.domain.leads.value_objects import ContactInfo
from src.infrastructure.persistence.repositories import lead_repository_mysql

_MYSQL_URL = "mysql+aiomysql://datamaq_leads:secret@127.0.0.1:3306/datamaq_leads"


@pytest.fixture(autouse=True)
def _reset_engine() -> Generator[None, None, None]:
    """Aísla el singleton `_engine` entre tests."""
    lead_repository_mysql._engine = None
    yield
    lead_repository_mysql._engine = None


def test_engine_mysql_no_usa_pool_pre_ping() -> None:
    """MySQL no debe configurar `pool_pre_ping` (incompatible con aiomysql)."""
    mock_create = MagicMock()
    with (
        patch.object(lead_repository_mysql, "create_async_engine", mock_create),
        patch.object(lead_repository_mysql.config, "DATABASE_URL", _MYSQL_URL),
    ):
        lead_repository_mysql._get_engine()

    assert mock_create.call_args is not None
    kwargs = mock_create.call_args.kwargs
    assert "pool_pre_ping" not in kwargs
    assert kwargs["pool_size"] == 3
    assert kwargs["max_overflow"] == 2
    assert kwargs["pool_recycle"] < 300  # wait_timeout de producción: 300 s


def test_engine_sqlite_sin_kwargs_mysql() -> None:
    """Un engine SQLite (desarrollo) no recibe kwargs de pool propios de MySQL."""
    mock_create = MagicMock()
    with (
        patch.object(lead_repository_mysql, "create_async_engine", mock_create),
        patch.object(lead_repository_mysql.config, "DATABASE_URL", "sqlite+aiosqlite:///data/dev.db"),
    ):
        lead_repository_mysql._get_engine()
    assert mock_create.call_args is not None
    kwargs = mock_create.call_args.kwargs
    assert "pool_size" not in kwargs
    assert "max_overflow" not in kwargs
    assert "pool_pre_ping" not in kwargs


@pytest.mark.asyncio
async def test_con_debug_el_registro_no_muestra_los_datos_guardados(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(lead_repository_mysql.config, "DEBUG", True)
    monkeypatch.setattr(lead_repository_mysql.config, "DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'debug.db'}")
    contacto = ContactInfo(name="Persona Inventada", email="inventada@example.com", phone="+541100000000", company=None)
    lead = Lead.create(contact=contacto, comment="Consulta inventada")
    await lead_repository_mysql.LeadRepositorySQL().save(lead)
    await lead_repository_mysql.cerrar_engine()
    assert "INSERT INTO leads" in caplog.text
    for dato in ("Persona Inventada", "inventada@example.com", "+541100000000", "Consulta inventada"):
        assert dato not in caplog.text


def test_engine_sin_database_url_falla_sin_crear_engine() -> None:
    """Sin DATABASE_URL no hay fallback a SQLite: el engine no se crea y el error es claro."""
    mock_create = MagicMock()
    with (
        patch.object(lead_repository_mysql, "create_async_engine", mock_create),
        patch.object(lead_repository_mysql.config, "DATABASE_URL", ""),
        pytest.raises(RuntimeError, match="DATABASE_URL no está definida"),
    ):
        lead_repository_mysql._get_engine()
    mock_create.assert_not_called()


def test_pool_recycle_menor_que_wait_timeout_de_produccion() -> None:
    """Regresión 2013: con pool_recycle >= wait_timeout el pool reusa conexiones cerradas por el servidor."""
    assert lead_repository_mysql.MYSQL_POOL_RECYCLE_S < 300


@pytest.mark.asyncio
async def test_save_persiste_columnas_tecnicas_y_ciclo_de_vida(tmp_path: Path) -> None:
    """Verifica que LeadRepositorySQL.save persista correctamente requisitos técnicos y status inicial."""
    db_file = tmp_path / "test_leads.db"
    db_url = f"sqlite+aiosqlite:///{db_file}"
    with patch.object(lead_repository_mysql.config, "DATABASE_URL", db_url):
        lead_repository_mysql._engine = None
        repo = lead_repository_mysql.LeadRepositorySQL()

        lead = Lead.create(
            contact=ContactInfo(
                name="Prueba Técnica",
                email="prueba@datamaq.com.ar",
                phone="+541155667788",
                company="DataMaq Test SA",
            ),
            comment="Revisión de ciclo de vida",
            distribuidora="Edenor",
            potencia_kw="120",
            servicio_interes="Bancos de Capacitores",
            utm_term="cos fi",
            utm_content="banner",
        )
        await repo.save(lead)

    with sqlite3.connect(db_file) as conn:
        row = conn.execute(
            "SELECT distribuidora, potencia_kw, servicio_interes, utm_term, utm_content, status FROM leads WHERE id = ?",
            (str(lead.id),),
        ).fetchone()

    assert row is not None
    assert row[0] == "Edenor"
    assert row[1] == "120"
    assert row[2] == "Bancos de Capacitores"
    assert row[3] == "cos fi"
    assert row[4] == "banner"
    assert row[5] == "nuevo"
