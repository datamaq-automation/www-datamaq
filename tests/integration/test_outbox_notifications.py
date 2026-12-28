"""tests/integration/test_outbox_notifications.py — Pruebas para Transactional Outbox Pattern (ISO 9001 §8.2.3)."""

import json
from pathlib import Path
from typing import Any

import pytest

from src.application.leads.use_cases.outbox_processor import OutboxNotificationProcessor
from src.application.leads.use_cases.submit_lead import SubmitLeadInput, SubmitLeadUseCase
from src.domain.leads.entities import Lead
from src.domain.leads.ports import NotificationGateway
from src.domain.leads.value_objects import ContactInfo
from src.infrastructure.persistence.repositories import lead_repository_mysql
from src.infrastructure.persistence.repositories.lead_repository_mysql import LeadRepositorySQL
from src.infrastructure.settings.config import config


@pytest.fixture(autouse=True)
def _reset_singleton(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    db_file = tmp_path / "test_outbox.db"
    url = f"sqlite+aiosqlite:///{db_file}"
    monkeypatch.setattr(config, "DATABASE_URL", url)
    monkeypatch.setattr(lead_repository_mysql, "_engine", None)


def _crear_lead_ejemplo() -> Lead:
    contact = ContactInfo(
        name="Ing. Martín Bossio",
        email="mbossio@molinos-sanmartin.com.ar",
        phone="+54 11 4455 6677",
        company="Molinos San Martín S.A.",
    )
    return Lead.create(
        contact=contact,
        comment="Requiere auditoría urgente de reactiva y presupuesto para banco automático.",
        distribuidora="Edenor",
        potencia_kw="380",
        servicio_interes="Bancos de Capacitores",
        utm_source="google",
        utm_medium="cpc",
        utm_campaign="sem-bancos-capacitores-gba",
    )


class DummyNotificationGateway(NotificationGateway):
    """Gateway de prueba para simular despachos exitosos o fallidos."""

    def __init__(self, should_fail: bool = False, exception: Exception | None = None) -> None:
        self.should_fail = should_fail
        self.exception = exception
        self.calls: list[dict[str, Any]] = []

    async def notify_lead(self, lead_data: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(lead_data)
        if self.exception:
            raise self.exception
        if self.should_fail:
            return {"status": "failed", "reason": "telegram_timeout_504"}
        return {"status": "sent", "channel": "telegram"}


@pytest.mark.asyncio
async def test_save_with_outbox_persiste_lead_y_registro_pendiente() -> None:
    repo = LeadRepositorySQL()
    lead = _crear_lead_ejemplo()
    payload = {"name": lead.contact.name, "company": lead.contact.company, "potencia_kw": "380"}

    outbox_id = await repo.save_with_outbox(lead, payload, channel="telegram")
    assert outbox_id is not None
    assert outbox_id > 0

    pending = await repo.get_pending_outbox(limit=10)
    assert len(pending) == 1
    assert pending[0]["id"] == outbox_id
    assert pending[0]["lead_id"] == str(lead.id)
    assert pending[0]["channel"] == "telegram"
    assert pending[0]["attempts"] == 0

    saved_payload = json.loads(pending[0]["payload"])
    assert saved_payload["name"] == "Ing. Martín Bossio"
    assert saved_payload["company"] == "Molinos San Martín S.A."


@pytest.mark.asyncio
async def test_mark_outbox_sent_actualiza_estado() -> None:
    repo = LeadRepositorySQL()
    lead = _crear_lead_ejemplo()
    payload = {"name": lead.contact.name}

    outbox_id = await repo.save_with_outbox(lead, payload, channel="telegram")
    assert outbox_id is not None

    await repo.mark_outbox_sent(outbox_id)

    pending = await repo.get_pending_outbox(limit=10)
    assert len(pending) == 0


@pytest.mark.asyncio
async def test_mark_outbox_failed_incrementa_intentos_y_falla_al_superar_maximo() -> None:
    repo = LeadRepositorySQL()
    lead = _crear_lead_ejemplo()
    payload = {"name": lead.contact.name}

    outbox_id = await repo.save_with_outbox(lead, payload, channel="telegram")
    assert outbox_id is not None

    # Primer intento fallido
    await repo.mark_outbox_failed(outbox_id, error_message="HTTP 502 Bad Gateway", max_attempts=2)
    pending_1 = await repo.get_pending_outbox(limit=10, max_attempts=2)
    assert len(pending_1) == 1
    assert pending_1[0]["attempts"] == 1

    # Segundo intento fallido: supera max_attempts=2, pasa a status="failed"
    await repo.mark_outbox_failed(outbox_id, error_message="HTTP 504 Gateway Timeout", max_attempts=2)
    pending_2 = await repo.get_pending_outbox(limit=10, max_attempts=2)
    assert len(pending_2) == 0


@pytest.mark.asyncio
async def test_outbox_processor_reintenta_y_despacha_exitosamente() -> None:
    repo = LeadRepositorySQL()
    gateway = DummyNotificationGateway(should_fail=False)
    processor = OutboxNotificationProcessor(repository=repo, notification_gateway=gateway)

    lead = _crear_lead_ejemplo()
    payload = {"name": lead.contact.name, "empresa": lead.contact.company}
    outbox_id = await repo.save_with_outbox(lead, payload, channel="telegram")
    assert outbox_id is not None

    resumen = await processor.process_pending(limit=5)
    assert resumen["processed"] == 1
    assert resumen["sent"] == 1
    assert resumen["failed"] == 0
    assert len(gateway.calls) == 1

    # Ya no debe haber registros pendientes
    pending = await repo.get_pending_outbox(limit=5)
    assert len(pending) == 0


@pytest.mark.asyncio
async def test_outbox_processor_registra_fallo_transitorio() -> None:
    repo = LeadRepositorySQL()
    gateway = DummyNotificationGateway(exception=ConnectionError("Telegram Bot API no responde"))
    processor = OutboxNotificationProcessor(repository=repo, notification_gateway=gateway)

    lead = _crear_lead_ejemplo()
    payload = {"name": lead.contact.name}
    outbox_id = await repo.save_with_outbox(lead, payload, channel="telegram")
    assert outbox_id is not None

    resumen = await processor.process_pending(limit=5, max_attempts=3)
    assert resumen["processed"] == 1
    assert resumen["sent"] == 0
    assert resumen["failed"] == 1

    # El registro sigue pendiente para el siguiente ciclo
    pending = await repo.get_pending_outbox(limit=5, max_attempts=3)
    assert len(pending) == 1
    assert pending[0]["attempts"] == 1


@pytest.mark.asyncio
async def test_submit_lead_use_case_marca_sent_cuando_notificacion_es_exitosa() -> None:
    repo = LeadRepositorySQL()
    gateway = DummyNotificationGateway(should_fail=False)
    use_case = SubmitLeadUseCase(repository=repo, notification_gateway=gateway)

    lead_input = SubmitLeadInput(
        name="Ing. Roberto Gomez",
        comment="Consulta por medidor SmartPlus.",
        email="rgomez@acero-norte.com.ar",
        phone="+54 11 9988 7766",
        company="Acero Norte S.R.L.",
        distribuidora="Edenor",
        potencia_kw="500",
        servicio_interes="Obras y Montaje",
    )

    resultado = await use_case.execute(lead_input)
    assert resultado.status == "success"
    assert "telegram" in resultado.notifications

    # Como el despacho inmediato tuvo éxito, el outbox quedó marcado como "sent" (no pending)
    pending = await repo.get_pending_outbox(limit=10)
    assert len(pending) == 0


@pytest.mark.asyncio
async def test_submit_lead_use_case_retiene_outbox_pending_cuando_notificacion_falla() -> None:
    repo = LeadRepositorySQL()
    gateway = DummyNotificationGateway(exception=TimeoutError("Timeout en conexión con Telegram"))
    use_case = SubmitLeadUseCase(repository=repo, notification_gateway=gateway)

    lead_input = SubmitLeadInput(
        name="Lic. Carlos Paez",
        comment="Evaluación energética ISO 50001.",
        email="cpaez@logistica-gba.com",
        phone="+54 11 3344 5566",
        company="Logística GBA S.A.",
    )

    resultado = await use_case.execute(lead_input)
    # Como la notificación falló pero se persistió en BD, es un partial_success
    assert resultado.status == "partial_success"
    assert len(resultado.errors) > 0

    # La alerta quedó retenida en outbox como pending para reintento
    pending = await repo.get_pending_outbox(limit=10)
    assert len(pending) == 1
    assert pending[0]["attempts"] == 1
    assert "Timeout" in (pending[0]["error_message"] or "")
