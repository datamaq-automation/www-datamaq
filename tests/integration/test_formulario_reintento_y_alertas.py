"""tests/integration/test_formulario_reintento_y_alertas.py — Tramos del formulario que fallaban de punta a punta.

1. El compuesto de canales daba la alerta por entregada aunque todos fallaran: el outbox no reintentaba.
2. El worker podía tomar una alerta que el request todavía estaba enviando y duplicarla.
3. Tras un error, el navegador reenviaba el mismo token de Turnstile (de un solo uso) y salía 400.
"""

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import text

from src.adapters.leads.gateways.composite_gateway import CompositeNotificationGateway
from src.adapters.leads.gateways.datamaq_hub_gateway import DatamaqHubGateway
from src.adapters.leads.gateways.ga4_measurement_gateway import GA4MeasurementGateway
from src.application.leads.use_cases.outbox_processor import OutboxNotificationProcessor
from src.application.leads.use_cases.submit_lead import SubmitLeadInput, SubmitLeadUseCase
from src.domain.leads.ports import NotificationGateway
from src.infrastructure.persistence.repositories import lead_repository_mysql
from src.infrastructure.persistence.repositories.lead_repository_mysql import LeadRepositorySQL
from src.infrastructure.settings.config import config
from tests.unit.soporte.arbol_js import url_con_dobles

_DOBLES_FORM = {
    "atribucion/arranque.js": "export const getAttributionSource = () => '';",
    "whatsapp/arranque.js": "export const captureAndPersistCampaign = () => null;",
    "compartido/logger.js": "export const error = () => {}; export const info = () => {};",
}


class Canal(NotificationGateway):
    def __init__(self, estado: str, alerta: bool = True) -> None:
        self.estado = estado
        self.es_alerta_al_equipo = alerta

    async def notify_lead(self, lead_data: dict[str, Any]) -> dict[str, Any]:
        if self.estado == "excepcion":
            raise ConnectionError("caído")
        return {"status": self.estado}

    async def notify_whatsapp_click(self, click_data: dict[str, Any]) -> dict[str, Any]:
        return {"status": self.estado}

    async def notify_direct_contact(self, contact_data: dict[str, Any]) -> dict[str, Any]:
        return {"status": self.estado}


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> LeadRepositorySQL:
    monkeypatch.setattr(config, "DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'alertas.db'}")
    monkeypatch.setattr(lead_repository_mysql, "_engine", None)
    return LeadRepositorySQL()


async def _enviar(repo: LeadRepositorySQL, canales: list[NotificationGateway]) -> str:
    caso = SubmitLeadUseCase(repository=repo, notification_gateway=CompositeNotificationGateway(canales))
    res = await caso.execute(SubmitLeadInput(name="Prueba", comment="Consulta", phone="+54 11 1111-1111"))
    return res.status


async def _fila_outbox(repo: LeadRepositorySQL) -> tuple[str, int]:
    async with repo._engine.connect() as conn:  # type: ignore[reportPrivateUsage]
        fila = (await conn.execute(text("SELECT status, attempts FROM lead_notifications_outbox"))).one()
    return str(fila[0]), int(fila[1])


def test_los_canales_de_medicion_e_integracion_no_cuentan_como_alerta() -> None:
    assert GA4MeasurementGateway.es_alerta_al_equipo is False
    assert DatamaqHubGateway.es_alerta_al_equipo is False


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("canales", "esperado"),
    [
        ([("excepcion", True), ("excepcion", True), ("sent", False)], "failed"),
        ([("failed", True), ("skipped", False)], "failed"),
        ([("excepcion", True), ("sent", True)], "completed"),
        ([("sent", False), ("failed", False)], "completed"),
        ([("failed", False), ("skipped", False)], "failed"),
    ],
)
async def test_compuesto_solo_completa_si_llego_la_alerta(canales: list[tuple[str, bool]], esperado: str) -> None:
    compuesto = CompositeNotificationGateway([Canal(estado, alerta) for estado, alerta in canales])
    assert (await compuesto.notify_lead({}))["status"] == esperado


@pytest.mark.asyncio
async def test_con_todos_los_canales_caidos_la_alerta_queda_pendiente_y_se_reintenta(repo: LeadRepositorySQL) -> None:
    assert await _enviar(repo, [Canal("excepcion"), Canal("excepcion")]) == "success"
    assert await _fila_outbox(repo) == ("pending", 1)

    async with repo._engine.begin() as conn:  # type: ignore[reportPrivateUsage]
        await conn.execute(text("UPDATE lead_notifications_outbox SET last_attempt_at = datetime('now', '-1 minutes')"))
    recuperado = CompositeNotificationGateway([Canal("sent"), Canal("excepcion")])
    resumen = await OutboxNotificationProcessor(repo, recuperado).process_pending(min_age_s=120)

    assert resumen == {"processed": 1, "sent": 1, "failed": 0}
    assert await _fila_outbox(repo) == ("sent", 1)


@pytest.mark.asyncio
async def test_el_worker_no_toma_una_alerta_recien_creada(repo: LeadRepositorySQL) -> None:
    await _enviar(repo, [Canal("sent"), Canal("sent")])
    async with repo._engine.begin() as conn:  # type: ignore[reportPrivateUsage]
        # Estado en que la ve el worker mientras el request todavía está enviando.
        await conn.execute(text("UPDATE lead_notifications_outbox SET status = 'pending'"))

    assert await repo.get_pending_outbox(min_age_s=120) == []

    async with repo._engine.begin() as conn:  # type: ignore[reportPrivateUsage]
        # Huérfana (proceso reiniciado a mitad del envío): pasado el margen sí se despacha.
        await conn.execute(text("UPDATE lead_notifications_outbox SET created_at = datetime('now', '-5 minutes')"))

    assert len(await repo.get_pending_outbox(min_age_s=120)) == 1


@pytest.mark.parametrize("respuesta", ["{ ok: false, status: 503 }", "{ ok: false, status: 400 }"])
def test_un_envio_fallido_reinicia_turnstile(respuesta: str) -> None:
    """Ejecuta FormManager.submitForm en Node con una respuesta de error."""
    script = (
        f"const m = await import({json.dumps(url_con_dobles('formularios/arranque.js', _DOBLES_FORM))});\n"
        "const widget = { id: 'widget' }; const reiniciados = [];\n"
        "globalThis.window = { turnstile: { reset: (w) => reiniciados.push(w.id) } };\n"
        f"globalThis.fetch = async () => ({respuesta});\n"
        "const yo = Object.create(m.FormManager.prototype);\n"
        "Object.assign(yo, { apiUrl: '/x', nextBtn: null, prevBtn: null, finalCtaText: 'x', collectData: () => ({}),\n"
        "  form: { querySelector: (s) => s === '.cf-turnstile' ? widget : (s === '.c-contact__error-msg' ? {} : null) } });\n"
        "await yo.submitForm();\n"
        "process.stdout.write(JSON.stringify(reiniciados));\n"
    )
    res = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    assert json.loads(res.stdout) == ["widget"]
