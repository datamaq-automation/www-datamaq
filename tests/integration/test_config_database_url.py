"""tests/integration/test_config_database_url.py — DATABASE_URL es obligatoria: sin fallback silencioso a SQLite."""

from unittest.mock import patch

import pytest

from src.infrastructure.settings import config


def test_require_devuelve_la_url_definida() -> None:
    with patch.object(config, "DATABASE_URL", "mysql+aiomysql://u:p@127.0.0.1:3306/datamaq_leads"):
        assert config.require_database_url() == "mysql+aiomysql://u:p@127.0.0.1:3306/datamaq_leads"


def test_require_falla_si_falta_la_url() -> None:
    with patch.object(config, "DATABASE_URL", ""), pytest.raises(RuntimeError, match="DATABASE_URL no está definida"):
        config.require_database_url()


def test_require_no_menciona_fallback_sqlite_en_el_mensaje_de_error() -> None:
    """El mensaje sugiere SQLite solo como valor explícito de desarrollo, no como default."""
    with patch.object(config, "DATABASE_URL", ""), pytest.raises(RuntimeError) as info:
        config.require_database_url()
    assert "Definila en .env" in str(info.value)


def test_git_commit_sha_sin_binario_git_devuelve_dev(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GIT_COMMIT_SHA", raising=False)
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    monkeypatch.setattr(config.shutil, "which", lambda _cmd: None)
    assert config._get_git_commit_sha() == "dev"


def test_git_commit_sha_fallo_subprocess_devuelve_dev(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GIT_COMMIT_SHA", raising=False)
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    monkeypatch.setattr(config.shutil, "which", lambda _cmd: "/usr/bin/git")

    def _falla(*_args: object, **_kwargs: object) -> object:
        raise OSError("git falló")

    monkeypatch.setattr(config.subprocess, "run", _falla)
    assert config._get_git_commit_sha() == "dev"
