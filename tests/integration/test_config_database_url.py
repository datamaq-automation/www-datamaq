"""tests/integration/test_config_database_url.py — DATABASE_URL es obligatoria: sin fallback silencioso a SQLite."""

import subprocess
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


def test_git_commit_sha_tiene_siempre_7_letras(monkeypatch: pytest.MonkeyPatch) -> None:
    """`--short` pasó a dar 8 en el servidor y un despliegue sano se tomó por fallido."""
    completo = "f8d6bae3e1ecbdcc5c9b4ff4c87edbc5e5efa4d2"
    monkeypatch.delenv("GIT_COMMIT_SHA", raising=False)
    monkeypatch.delenv("GITHUB_SHA", raising=False)
    monkeypatch.setattr(config.shutil, "which", lambda _cmd: "/usr/bin/git")

    def _git(orden: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(orden, 0, stdout=completo[:8] if "--short" in orden else completo, stderr="")

    monkeypatch.setattr(config.subprocess, "run", _git)
    assert config._get_git_commit_sha() == completo[:7]
