"""tests/unit/test_public_readiness.py — Pruebas de require_public_dir y /ready con public/."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient

from src.domain.leads.repositories import LeadRepository
from src.infrastructure.fastapi.app import app
from src.infrastructure.fastapi.dependencies import get_lead_repository
from src.infrastructure.settings import config


def test_require_public_dir_falla_si_falta_index(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(config, "PUBLIC_DIR", str(tmp_path))
    with pytest.raises(RuntimeError, match="Sitio estático no generado"):
        config.require_public_dir()


def test_require_public_dir_ok_si_existe_index(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("ok", encoding="utf-8")
    monkeypatch.setattr(config, "PUBLIC_DIR", str(tmp_path))
    assert config.require_public_dir() == tmp_path


@pytest.mark.asyncio
async def test_ready_devuelve_503_si_falta_public(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    mock_repo = AsyncMock(spec=LeadRepository)
    mock_repo.is_healthy.return_value = True
    app.dependency_overrides[get_lead_repository] = lambda: mock_repo
    monkeypatch.setattr(config, "PUBLIC_DIR", str(tmp_path))
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/ready")
        assert resp.status_code == 503
        data = resp.json()
        assert data["checks"]["db_accessible"] is True
        assert data["checks"]["public_ready"] is False
    finally:
        app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_ready_devuelve_200_si_db_y_public_ok(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("ok", encoding="utf-8")
    mock_repo = AsyncMock(spec=LeadRepository)
    mock_repo.is_healthy.return_value = True
    app.dependency_overrides[get_lead_repository] = lambda: mock_repo
    monkeypatch.setattr(config, "PUBLIC_DIR", str(tmp_path))
    try:
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            resp = await client.get("/ready")
        assert resp.status_code == 200
        data = resp.json()
        assert data["checks"] == {"db_accessible": True, "public_ready": True}
    finally:
        app.dependency_overrides.clear()
