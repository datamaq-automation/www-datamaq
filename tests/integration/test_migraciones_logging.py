"""tests/integration/test_migraciones_logging.py — alembic no debe silenciar los loggers de la aplicación.

Regresión: alembic/env.py llamaba a fileConfig() con el valor por defecto, que desactiva los loggers
existentes. Tras correr una migración con el alembic.ini como configuración de logging, el logger
"app" quedaba deshabilitado y los tests de logging (caplog) dejaban de capturar.
"""

import logging
from pathlib import Path

import pytest
from alembic.config import Config

from alembic import command
from src.infrastructure.settings.config import config

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def test_upgrade_con_config_file_no_desactiva_loggers_existentes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    logger_app = logging.getLogger("app")
    logger_app.disabled = False
    monkeypatch.setattr(config, "DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'logging.db'}")
    cfg = Config(str(REPO_ROOT / "alembic.ini"))  # config_file_name presente: env.py llama a fileConfig
    cfg.set_main_option("script_location", str(REPO_ROOT / "alembic"))

    command.upgrade(cfg, "head")

    assert logging.getLogger("app").disabled is False
