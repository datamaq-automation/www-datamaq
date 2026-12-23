"""tests/integration/test_preparar_base_local.py — La base de desarrollo se prepara sin riesgo (#281)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import sqlite3
from pathlib import Path

import pytest

from src.infrastructure.cli import preparar_base_local
from src.infrastructure.settings import config


def _correr(monkeypatch: pytest.MonkeyPatch, url: str) -> int:
    monkeypatch.setattr(config, "DATABASE_URL", url)
    return preparar_base_local.main()


def test_crea_las_tablas_y_repetirlo_conserva_los_datos(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    archivo = tmp_path / "nueva" / "leads.db"
    assert _correr(monkeypatch, f"sqlite+aiosqlite:///{archivo}") == 0
    with sqlite3.connect(archivo) as base:
        tablas = {fila[0] for fila in base.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        base.execute(
            "INSERT INTO lead_notifications_outbox (lead_id, channel, payload, status, attempts, created_at)"
            " VALUES ('x', 'telegram', '{}', 'pending', 0, CURRENT_TIMESTAMP)"
        )
    assert {"leads", "lead_notifications_outbox"} <= tablas
    assert _correr(monkeypatch, f"sqlite+aiosqlite:///{archivo}") == 0
    with sqlite3.connect(archivo) as base:
        assert base.execute("SELECT count(*) FROM lead_notifications_outbox").fetchone() == (1,)


@pytest.mark.parametrize("url", ["mysql+aiomysql://usuario:secreta@127.0.0.1/leads", "sqlite+aiosqlite:///:memory:"])
def test_se_niega_si_no_es_un_archivo_sqlite_local(
    url: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _correr(monkeypatch, url) == 1
    salida = capsys.readouterr()
    assert "SQLite local" in salida.err
    assert "secreta" not in salida.err + salida.out


def test_avisa_si_la_base_es_de_una_version_anterior(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    archivo = tmp_path / "leads.db"
    with sqlite3.connect(archivo) as base:
        base.execute("CREATE TABLE leads (id VARCHAR(36) PRIMARY KEY)")
    assert _correr(monkeypatch, f"sqlite+aiosqlite:///{archivo}") == 1
    assert "leads.name" in capsys.readouterr().err
