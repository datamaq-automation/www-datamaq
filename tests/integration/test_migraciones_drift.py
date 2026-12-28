"""tests/integration/test_migraciones_drift.py — Guardia contra el drift entre models.py y la cadena de alembic.

Caso que motivó el test (2026-10-10): lead_source estaba en el modelo y en producción, pero ninguna
migración la creaba. Una base armada solo con alembic no tenía la columna y el guardado fallaba.

- Base vacía + `upgrade head` debe quedar con el mismo esquema que Base.metadata (sin drift).
- Base en revisión 04 que ya tiene las columnas (como producción) debe pasar por la 05 como no-op.
"""

import re
import sqlite3
from pathlib import Path
from typing import Any

import pytest
from alembic.config import Config

from alembic import command
from src.infrastructure.persistence.models.leads import Base
from src.infrastructure.settings.config import config

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
REVISION_04 = "8f6e2c1a3d5b"
REVISION_05 = "c3a9d2e7f1b4"
REVISION_06 = "e4b7a1c8f2d5"
REVISION_07 = "f5c8b2d9a3e6"
REVISION_08 = "a7d3e9f1c2b8"
REVISION_09 = "b8e4f2a6c1d9"
REVISION_10 = "c9f1a3d7e2b5"
REVISION_11 = "d1a7c4e9b3f6"
REVISION_12 = "e2b8d5f0c4a7"


def _alembic_config(url: str, monkeypatch: pytest.MonkeyPatch) -> Config:
    """Apunta alembic a una base temporal sin tocar la base de desarrollo ni producción."""
    monkeypatch.setattr(config, "DATABASE_URL", url)
    # Sin config_file_name: env.py no llama a fileConfig, que desactivaría los loggers de la app
    # y rompería los tests de logging que usan caplog.
    cfg = Config()
    cfg.set_main_option("script_location", str(REPO_ROOT / "alembic"))
    return cfg


def _columnas_sqlite(path: Path) -> dict[str, tuple[str, bool]]:
    """nombre -> (tipo normalizado, es_nullable) según PRAGMA table_info."""
    with sqlite3.connect(path) as conn:
        filas = conn.execute("PRAGMA table_info(leads)").fetchall()
    return {f[1]: (re.sub(r"\s+", "", f[2]).upper(), not bool(f[3])) for f in filas}


def _columnas_sqlite_outbox(path: Path) -> dict[str, tuple[str, bool]]:
    """nombre -> (tipo normalizado, es_nullable) según PRAGMA table_info para lead_notifications_outbox."""
    with sqlite3.connect(path) as conn:
        filas = conn.execute("PRAGMA table_info(lead_notifications_outbox)").fetchall()
    return {f[1]: (re.sub(r"\s+", "", f[2]).upper(), not bool(f[3])) for f in filas}


def _columnas_modelo() -> dict[str, tuple[str, bool]]:
    tabla = Base.metadata.tables["leads"]
    return {c.name: (re.sub(r"\s+", "", str(c.type)).upper(), bool(c.nullable)) for c in tabla.columns}


def _columnas_modelo_outbox() -> dict[str, tuple[str, bool]]:
    tabla = Base.metadata.tables["lead_notifications_outbox"]
    return {c.name: (re.sub(r"\s+", "", str(c.type)).upper(), bool(c.nullable)) for c in tabla.columns}


def _version(path: Path) -> str | None:
    with sqlite3.connect(path) as conn:
        fila = conn.execute("SELECT version_num FROM alembic_version").fetchone()
    return fila[0] if fila else None


def test_base_vacia_con_upgrade_head_no_tiene_drift(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    destino = tmp_path / "vacia.db"
    cfg = _alembic_config(f"sqlite+aiosqlite:///{destino}", monkeypatch)
    command.upgrade(cfg, "head")

    real = _columnas_sqlite(destino)
    modelo = _columnas_modelo()

    assert set(real) == set(modelo), (
        f"columnas distintas: solo_modelo={set(modelo) - set(real)} solo_db={set(real) - set(modelo)}"
    )
    for nombre, esperado in modelo.items():
        assert real[nombre] == esperado, f"drift en {nombre}: db={real[nombre]} modelo={esperado}"

    real_outbox = _columnas_sqlite_outbox(destino)
    modelo_outbox = _columnas_modelo_outbox()
    assert set(real_outbox) == set(modelo_outbox), (
        f"columnas outbox distintas: solo_modelo={set(modelo_outbox) - set(real_outbox)} solo_db={set(real_outbox) - set(modelo_outbox)}"
    )
    for nombre, esperado in modelo_outbox.items():
        assert real_outbox[nombre] == esperado, f"drift en outbox.{nombre}: db={real_outbox[nombre]} modelo={esperado}"

    assert _version(destino) == REVISION_12


def test_upgrade_05_sobre_base_que_ya_tiene_lead_source_es_no_op(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Simula producción: revisión 04 y lead_source ya presente. La 05 no debe fallar ni cambiar el esquema."""
    destino = tmp_path / "prod_like.db"
    cfg = _alembic_config(f"sqlite+aiosqlite:///{destino}", monkeypatch)
    command.upgrade(cfg, REVISION_04)
    with sqlite3.connect(destino) as conn:
        conn.execute("ALTER TABLE leads ADD COLUMN lead_source VARCHAR(80) NULL")
        conn.commit()
    antes = _columnas_sqlite(destino)

    command.upgrade(cfg, REVISION_05)

    despues = _columnas_sqlite(destino)
    assert despues == antes, "la 05 modificó el esquema de una base que ya tenía lead_source"
    assert _version(destino) == REVISION_05


def test_upgrade_05_agrega_lead_source_cuando_falta(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Base en 04 sin lead_source (la situación de desarrollo): la 05 la agrega con el tipo del modelo."""
    destino = tmp_path / "sin_lead_source.db"
    cfg = _alembic_config(f"sqlite+aiosqlite:///{destino}", monkeypatch)
    command.upgrade(cfg, REVISION_04)
    assert "lead_source" not in _columnas_sqlite(destino)

    command.upgrade(cfg, REVISION_05)

    assert _columnas_sqlite(destino)["lead_source"] == ("VARCHAR(80)", True)


def test_downgrade_05_no_borra_lead_source(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """El downgrade es no-op: borrar lead_source en producción perdería datos."""
    destino = tmp_path / "downgrade.db"
    cfg = _alembic_config(f"sqlite+aiosqlite:///{destino}", monkeypatch)
    command.upgrade(cfg, "head")
    command.downgrade(cfg, REVISION_04)
    assert "lead_source" in _columnas_sqlite(destino)


def test_upgrade_06_agrega_columnas_tecnicas_y_ciclo_de_vida(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Base en 05: la revisión 06 agrega las 10 columnas técnicas y de ciclo de vida con índices."""
    destino = tmp_path / "rev06.db"
    cfg = _alembic_config(f"sqlite+aiosqlite:///{destino}", monkeypatch)
    command.upgrade(cfg, REVISION_05)

    columnas_05 = _columnas_sqlite(destino)
    assert "distribuidora" not in columnas_05
    assert "status" not in columnas_05

    command.upgrade(cfg, REVISION_06)

    columnas_06 = _columnas_sqlite(destino)
    assert columnas_06["distribuidora"] == ("VARCHAR(50)", True)
    assert columnas_06["potencia_kw"] == ("VARCHAR(50)", True)
    assert columnas_06["servicio_interes"] == ("VARCHAR(80)", True)
    assert columnas_06["utm_term"] == ("VARCHAR(255)", True)
    assert columnas_06["utm_content"] == ("VARCHAR(255)", True)
    assert columnas_06["status"] == ("VARCHAR(20)", False)
    assert columnas_06["contacted_at"] == ("DATETIME", True)
    assert columnas_06["quoted_at"] == ("DATETIME", True)
    assert columnas_06["closed_at"] == ("DATETIME", True)
    assert columnas_06["rejection_reason"] == ("TEXT", True)
    assert _version(destino) == REVISION_06


def test_downgrade_06_revierte_columnas_e_indices(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Downgrade de 06 a 05 revierte limpiamente las 10 columnas técnicas y de ciclo de vida."""
    destino = tmp_path / "rev06_down.db"
    cfg = _alembic_config(f"sqlite+aiosqlite:///{destino}", monkeypatch)
    command.upgrade(cfg, REVISION_06)
    assert "status" in _columnas_sqlite(destino)

    command.downgrade(cfg, REVISION_05)
    columnas_post = _columnas_sqlite(destino)
    assert "status" not in columnas_post
    assert "distribuidora" not in columnas_post
    assert _version(destino) == REVISION_05


def test_upgrade_07_crea_tabla_outbox_e_indices(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Base en 06: la revisión 07 crea la tabla lead_notifications_outbox e índices."""
    destino = tmp_path / "rev07.db"
    cfg = _alembic_config(f"sqlite+aiosqlite:///{destino}", monkeypatch)
    command.upgrade(cfg, REVISION_06)

    assert "lead_notifications_outbox" not in _columnas_sqlite_outbox(destino)

    command.upgrade(cfg, REVISION_07)

    columnas_07 = _columnas_sqlite_outbox(destino)
    assert columnas_07["id"] == ("INTEGER", False)
    assert columnas_07["lead_id"] == ("VARCHAR(40)", False)
    assert columnas_07["channel"] == ("VARCHAR(20)", False)
    assert columnas_07["payload"] == ("TEXT", False)
    assert columnas_07["status"] == ("VARCHAR(20)", False)
    assert columnas_07["attempts"] == ("INTEGER", False)
    assert columnas_07["last_attempt_at"] == ("DATETIME", True)
    assert columnas_07["sent_at"] == ("DATETIME", True)
    assert columnas_07["error_message"] == ("TEXT", True)
    assert columnas_07["created_at"] == ("DATETIME", False)
    assert _version(destino) == REVISION_07


def test_downgrade_07_elimina_tabla_outbox(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Downgrade de 07 a 06 elimina la tabla lead_notifications_outbox."""
    destino = tmp_path / "rev07_down.db"
    cfg = _alembic_config(f"sqlite+aiosqlite:///{destino}", monkeypatch)
    command.upgrade(cfg, REVISION_07)
    assert "payload" in _columnas_sqlite_outbox(destino)

    command.downgrade(cfg, REVISION_06)
    assert not _columnas_sqlite_outbox(destino)
    assert _version(destino) == REVISION_06


def test_helpers_detectan_drift_sintetico(tmp_path: Path) -> None:
    """Sanidad del propio test: una base sin lead_source sí debe reportarse como drift."""
    destino = tmp_path / "sintetica.db"
    with sqlite3.connect(destino) as conn:
        conn.execute("CREATE TABLE leads (id VARCHAR(40) PRIMARY KEY)")
    real: dict[str, Any] = _columnas_sqlite(destino)
    assert set(_columnas_modelo()) - set(real)


def test_upgrade_09_agrega_gbraid_y_wbraid_y_downgrade_las_quita(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Base en 08: la 09 agrega gbraid y wbraid nullable (#115); el downgrade las quita."""
    destino = tmp_path / "rev09.db"
    cfg = _alembic_config(f"sqlite+aiosqlite:///{destino}", monkeypatch)
    command.upgrade(cfg, REVISION_08)
    assert "gbraid" not in _columnas_sqlite(destino)

    command.upgrade(cfg, REVISION_09)
    columnas = _columnas_sqlite(destino)
    assert columnas["gbraid"] == ("VARCHAR(255)", True)
    assert columnas["wbraid"] == ("VARCHAR(255)", True)
    assert _version(destino) == REVISION_09

    command.downgrade(cfg, REVISION_08)
    assert "gbraid" not in _columnas_sqlite(destino) and "wbraid" not in _columnas_sqlite(destino)


def test_upgrade_10_agrega_la_conservacion_sin_marcar_nada_existente(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Base en 09 con una consulta: la 10 agrega converted_at y anonymized_at en NULL; el downgrade las quita."""
    destino = tmp_path / "rev10.db"
    cfg = _alembic_config(f"sqlite+aiosqlite:///{destino}", monkeypatch)
    command.upgrade(cfg, REVISION_09)
    with sqlite3.connect(destino) as conn:
        conn.execute(
            "INSERT INTO leads (id, name, comment, created_at) VALUES ('l1', 'Ana', 'hola', '2024-01-01 00:00:00')"
        )

    command.upgrade(cfg, REVISION_10)
    columnas = _columnas_sqlite(destino)
    assert columnas["converted_at"] == ("DATETIME", True)
    assert columnas["anonymized_at"] == ("DATETIME", True)
    with sqlite3.connect(destino) as conn:
        assert conn.execute("SELECT converted_at, anonymized_at FROM leads WHERE id = 'l1'").fetchone() == (None, None)
    assert _version(destino) == REVISION_10

    command.downgrade(cfg, REVISION_09)
    assert "converted_at" not in _columnas_sqlite(destino) and "anonymized_at" not in _columnas_sqlite(destino)


def test_la_12_crea_las_esperas_del_chat_como_el_modelo_y_el_downgrade_la_quita(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Solo el número de conversación y las horas: ninguna columna para textos o datos de la persona (#353)."""
    destino = tmp_path / "rev12.db"
    cfg = _alembic_config(f"sqlite+aiosqlite:///{destino}", monkeypatch)
    command.upgrade(cfg, REVISION_12)
    with sqlite3.connect(destino) as conn:
        filas = conn.execute("PRAGMA table_info(chat_esperas)").fetchall()
    reales = {f[1]: (f[2], not bool(f[3])) for f in filas}
    tabla = Base.metadata.tables["chat_esperas"]
    assert reales == {c.name: (str(c.type), bool(c.nullable)) for c in tabla.columns}
    assert set(reales) == {"conversacion_id", "vence_en", "tomada_hasta"}

    command.downgrade(cfg, REVISION_11)
    with sqlite3.connect(destino) as conn:
        assert conn.execute("PRAGMA table_info(chat_esperas)").fetchall() == []
