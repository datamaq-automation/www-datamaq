"""tests/e2e/test_chatbot_calificacion.py — Tests de modo directo/asistido, descarte silencioso y GA4 (#185/#188)."""

import json
import subprocess
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from src.application.leads.use_cases.submit_lead import SubmitLeadInput, SubmitLeadUseCase
from src.domain.leads.entities import Lead
from src.infrastructure.fastapi.app import app
from src.infrastructure.settings.config import config
from tests.unit.soporte.arbol_js import url_modulo


class _RepoStub:
    """Repositorio en memoria para verificar save vs save_with_outbox sin tocar BD real."""

    def __init__(self) -> None:
        self.saved_leads: list[Lead] = []
        self.outbox_leads: list[Lead] = []

    async def find_recent_contacts(self, since: Any) -> list[tuple[str, str | None, str | None]]:
        return []

    async def save(self, lead: Lead) -> None:
        self.saved_leads.append(lead)

    async def save_with_outbox(
        self,
        lead: Lead,
        notification_payload: dict[str, Any],
        channel: str = "telegram",
        submission_key: str | None = None,
        *,
        abrir_conversacion: bool = False,
    ) -> int:
        self.outbox_leads.append(lead)
        return 1

    async def mark_outbox_sent(self, outbox_id: int) -> None:
        return None

    async def mark_outbox_failed(self, outbox_id: int, error: str) -> None:
        return None


from pathlib import Path

from src.infrastructure.plantillas.generador import generar_sitio_publico


@pytest.mark.asyncio
async def test_fab_modo_directo_renderiza_whatsapp(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(config, "CHATBOT_MODO_ASISTIDO", False)
    monkeypatch.setattr(config, "PUBLIC_DIR", str(tmp_path))
    generar_sitio_publico(public_dir=tmp_path)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as client:
        html = (await client.get("/landing/adquisicion-datos-produccion")).text
    assert 'class="c-whatsapp-fab' in html
    assert "https://wa.me/" in html
    assert 'data-component="chatbot-fab"' not in html
    assert 'id="dm-chatbot-widget"' not in html


@pytest.mark.asyncio
async def test_fab_modo_asistido_renderiza_widget_chatbot(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(config, "CHATBOT_MODO_ASISTIDO", True)
    monkeypatch.setattr(config, "PUBLIC_DIR", str(tmp_path))
    generar_sitio_publico(public_dir=tmp_path)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as client:
        html = (await client.get("/landing/adquisicion-datos-produccion")).text
    assert 'data-component="chatbot-fab"' in html
    assert 'data-chatbot-mode="asistido"' in html
    assert 'id="dm-chatbot-widget"' in html


@pytest.mark.asyncio
async def test_use_case_descarte_silencioso_persiste_sin_outbox_ni_alerta() -> None:
    repo = _RepoStub()
    gateway = AsyncMock()
    use_case = SubmitLeadUseCase(repository=repo, notification_gateway=gateway)  # type: ignore[arg-type]

    result = await use_case.execute(
        SubmitLeadInput(
            name="Prospecto descartado (chatbot)",
            comment="[Chatbot asistido] Necesidad: Bancos de capacitores / factor de potencia",
            lead_source="chatbot_asistido",
            qualification_status="descartado",
            rejection_reason="fuera_alcance_factor_potencia",
        )
    )

    assert result.status == "discarded"
    assert result.notifications == []
    assert len(repo.saved_leads) == 1
    assert repo.saved_leads[0].status == "descartado"
    assert repo.saved_leads[0].rejection_reason == "fuera_alcance_factor_potencia"
    assert repo.outbox_leads == []
    gateway.notify_lead.assert_not_awaited()


@pytest.mark.asyncio
async def test_use_case_lead_calificado_envia_outbox_y_notificacion() -> None:
    repo = _RepoStub()
    gateway = AsyncMock()
    gateway.notify_lead.return_value = {"status": "sent", "channel": "telegram"}
    use_case = SubmitLeadUseCase(repository=repo, notification_gateway=gateway)  # type: ignore[arg-type]

    result = await use_case.execute(
        SubmitLeadInput(
            name="Martín Gómez",
            phone="+54 9 11 5555-1234",
            comment="[Chatbot asistido] Necesidad: Bajada de datos a PC local",
            lead_source="chatbot_asistido",
        )
    )

    assert result.status == "success"
    assert result.notifications == ["telegram"]
    assert len(repo.outbox_leads) == 1
    assert repo.outbox_leads[0].status == "nuevo"
    gateway.notify_lead.assert_awaited_once()


@pytest.mark.asyncio
async def test_endpoint_contact_descartado_no_notifica() -> None:
    repo = _RepoStub()
    gateway = AsyncMock()

    from src.infrastructure.fastapi.dependencies import get_lead_repository, get_notification_gateway

    app.dependency_overrides[get_lead_repository] = lambda: repo
    app.dependency_overrides[get_notification_gateway] = lambda: gateway
    try:
        with patch("src.infrastructure.fastapi.routers.contact_routes.verificar_token", return_value=True):
            async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                resp = await client.post(
                    "/api/v1/contact",
                    json={
                        "name": "Prospecto descartado (chatbot)",
                        "comment": "[Chatbot asistido] Necesidad: Obra en Media Tensión",
                        "leadSource": "chatbot_asistido",
                        "qualificationStatus": "descartado",
                        "rejectionReason": "fuera_alcance_media_tension",
                    },
                )
        assert resp.status_code == 201
        data = resp.json()
        assert data["submitStatus"] == "discarded"
        assert len(repo.saved_leads) == 1
        assert repo.saved_leads[0].status == "descartado"
        assert repo.outbox_leads == []
        gateway.notify_lead.assert_not_awaited()
    finally:
        app.dependency_overrides.clear()


def test_chatbot_js_emite_ga4_solo_cuando_califica() -> None:
    script = (
        f"const m = await import({json.dumps(url_modulo('chatbot/arranque.js'))});\n"
        "const eventos = [];\n"
        "globalThis.document = { referrer: '' };\n"
        "globalThis.window = { location: { href: 'https://datamaq.com.ar/' }, gtag: (c, n, p) => { if (c === 'event') eventos.push([n, p.event_label]); } };\n"
        "m.emitirEventoCalificacion(false);\n"
        "const trasDescarte = [...eventos];\n"
        "m.emitirEventoCalificacion(true);\n"
        "const payloadDesc = m.construirPayloadChatbot({ necesidad: 'FP', equipos: '', zona: '', name: 'X', phone: '', company: '', email: '', honeypot: '', qualified: false, rejectionReason: 'fuera_alcance_factor_potencia' });\n"
        "process.stdout.write(JSON.stringify({ trasDescarte, eventos, payloadDesc }));\n"
    )
    res = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    out = json.loads(res.stdout)
    assert out["trasDescarte"] == []
    assert out["eventos"] == [
        ["generate_lead", "chatbot_asistido"],
        ["generate_lead_industrial", "chatbot_asistido"],
    ]
    assert out["payloadDesc"]["qualificationStatus"] == "descartado"
    assert out["payloadDesc"]["rejectionReason"] == "fuera_alcance_factor_potencia"
