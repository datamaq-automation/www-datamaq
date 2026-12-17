"""tests/e2e/test_click_ids_google_ads.py — gclid, gbraid y wbraid por separado hasta la base (#115).

Google Ads importa las conversiones offline con gclid, gbraid y wbraid en campos
distintos. Antes el sitio colapsaba los tres en `gclid`, y un gbraid o un wbraid cargado
como gclid se rechaza. Se verifica:
- la captura en el navegador (Node) los guarda por separado;
- el POST de contacto los pasa por separado al repositorio;
- el repositorio los persiste en columnas propias;
- el health check falla si a la tabla le falta una columna del INSERT.
"""

import json
import sqlite3
import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from src.application.gateways.notification_gateway import NotificationGateway
from src.domain.leads.entities import Lead
from src.domain.leads.repositories import LeadRepository
from src.domain.leads.value_objects import ContactInfo
from src.infrastructure.fastapi.app import app
from src.infrastructure.fastapi.dependencies import get_lead_repository, get_notification_gateway
from src.infrastructure.fastapi.middleware import _rate_store  # type: ignore[reportPrivateUsage]
from src.infrastructure.persistence.mysql import lead_repository_mysql

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
WHATSAPP_JS = REPO_ROOT / "static/js/modules/WhatsAppDynamicMessage.js"


def _capturar(query: str) -> dict[str, Any]:
    script = f"""
import fs from 'node:fs';
const code = fs.readFileSync({json.dumps(str(WHATSAPP_JS))}, 'utf8')
  .replace("import {{ warn as logWarn }} from './logger.js';", 'const logWarn = () => {{}};');
const almacen = {{}};
globalThis.window = {{ location: {{ search: {json.dumps(query)} }} }};
globalThis.sessionStorage = {{ setItem: (k, v) => {{ almacen[k] = v; }}, getItem: (k) => almacen[k] ?? null }};
const m = await import('data:text/javascript;base64,' + Buffer.from(code).toString('base64'));
process.stdout.write(JSON.stringify(m.captureAndPersistCampaign()));
"""
    res = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    datos: dict[str, Any] = json.loads(res.stdout)
    return datos


@pytest.mark.parametrize(  # type: ignore
    ("query", "esperado"),
    [
        ("?gclid=G1", {"gclid": "G1", "gbraid": None, "wbraid": None}),
        ("?gbraid=B1", {"gclid": None, "gbraid": "B1", "wbraid": None}),
        ("?wbraid=W1&utm_source=google", {"gclid": None, "gbraid": None, "wbraid": "W1"}),
    ],
)
def test_captura_separa_los_click_ids(query: str, esperado: dict[str, str | None]) -> None:
    datos = _capturar(query)
    assert {k: datos[k] for k in ("gclid", "gbraid", "wbraid")} == esperado


@pytest.fixture
def _repo_mock() -> Iterator[AsyncMock]:
    _rate_store.clear()
    repo = AsyncMock(spec=LeadRepository)
    repo.save_with_outbox.return_value = None
    gateway = AsyncMock(spec=NotificationGateway)
    gateway.notify_lead.return_value = {"status": "sent", "channel": "telegram"}
    app.dependency_overrides[get_lead_repository] = lambda: repo
    app.dependency_overrides[get_notification_gateway] = lambda: gateway
    try:
        yield repo
    finally:
        _rate_store.clear()
        app.dependency_overrides.pop(get_lead_repository, None)
        app.dependency_overrides.pop(get_notification_gateway, None)


@pytest.mark.asyncio  # type: ignore
async def test_post_de_contacto_pasa_los_click_ids_por_separado(_repo_mock: AsyncMock) -> None:
    payload = {
        "name": "Prueba Ads",
        "email": "ads@empresa.com.ar",
        "comment": "Consulta desde anuncio",
        "gclid": "G1",
        "gbraid": "B1",
        "wbraid": "W1",
    }
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        resp = await ac.post("/api/v1/contact", json=payload)
    assert resp.status_code == 201, resp.text
    lead: Lead = _repo_mock.save_with_outbox.call_args.args[0]
    assert (lead.gclid, lead.gbraid, lead.wbraid) == ("G1", "B1", "W1")


@pytest.mark.asyncio  # type: ignore
async def test_repositorio_persiste_gbraid_y_wbraid(tmp_path: Path) -> None:
    db_file = tmp_path / "leads.db"
    with patch.object(lead_repository_mysql.config, "DATABASE_URL", f"sqlite+aiosqlite:///{db_file}"):
        lead_repository_mysql._engine = None  # type: ignore[reportPrivateUsage]
        repo = lead_repository_mysql.LeadRepositorySQL()
        lead = Lead.create(
            contact=ContactInfo(name="Prueba", email="p@empresa.com.ar"),
            comment="Clic de iOS",
            gbraid="B1",
            wbraid="W1",
        )
        await repo.save(lead)
        assert await repo.is_healthy()
    lead_repository_mysql._engine = None  # type: ignore[reportPrivateUsage]
    with sqlite3.connect(db_file) as conn:
        fila = conn.execute("SELECT gclid, gbraid, wbraid FROM leads WHERE id = ?", (str(lead.id),)).fetchone()
    assert fila == (None, "B1", "W1")


@pytest.mark.asyncio  # type: ignore
async def test_health_check_falla_si_falta_una_columna_del_insert(tmp_path: Path) -> None:
    """Una migración sin aplicar tiene que dar 503 en /ready, no leads perdidos (incidente 2026-09)."""
    db_file = tmp_path / "leads_viejo.db"
    with sqlite3.connect(db_file) as conn:
        conn.execute("CREATE TABLE leads (id TEXT PRIMARY KEY, name TEXT, gclid TEXT)")
    with patch.object(lead_repository_mysql.config, "DATABASE_URL", f"sqlite+aiosqlite:///{db_file}"):
        lead_repository_mysql._engine = None  # type: ignore[reportPrivateUsage]
        repo = lead_repository_mysql.LeadRepositorySQL()
        assert not await repo.is_healthy()
    lead_repository_mysql._engine = None  # type: ignore[reportPrivateUsage]
