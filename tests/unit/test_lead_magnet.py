"""tests/unit/test_lead_magnet.py — Pruebas RED del lead magnet: propagación de `lead_source` por el pipeline."""

from typing import Any

import pytest

from src.application.leads.dtos.lead_dto import ContactSubmitPayload
from src.application.leads.use_cases.submit_lead import SubmitLeadInput, SubmitLeadUseCase
from src.domain.leads.entities import Lead
from src.domain.leads.ports import LeadRepository, NotificationGateway
from src.domain.leads.value_objects import ContactInfo

LEAD_SOURCE = "lead_magnet_auditoria"


def test_contact_payload_accepts_lead_source():
    payload = ContactSubmitPayload.model_validate(
        {
            "name": "Agustín",
            "comment": "Quiero la auditoría energética",
            "phone": "1155550000",
            "leadSource": LEAD_SOURCE,
        }
    )
    assert payload.leadSource == LEAD_SOURCE


def test_contact_payload_lead_source_defaults_none():
    payload = ContactSubmitPayload.model_validate({"name": "Agustín", "comment": "Hola", "phone": "1155550000"})
    assert payload.leadSource is None


def test_lead_entity_stores_lead_source():
    lead = Lead.create(
        contact=ContactInfo(name="Agustín"),
        comment="Quiero la auditoría",
        lead_source=LEAD_SOURCE,
    )
    assert lead.lead_source == LEAD_SOURCE


def test_submit_lead_input_accepts_lead_source():
    input_ = SubmitLeadInput(name="Agustín", comment="Quiero la auditoría", lead_source=LEAD_SOURCE)
    assert input_.lead_source == LEAD_SOURCE


@pytest.mark.asyncio
async def test_submit_lead_use_case_propagates_lead_source():
    class InMemoryLeadRepo(LeadRepository):
        def __init__(self) -> None:
            self.saved: list[Lead] = []

        async def save(self, lead: Lead) -> None:
            self.saved.append(lead)

        async def save_with_outbox(
            self,
            lead: Lead,
            notification_payload: dict[str, Any],
            channel: str = "telegram",
            submission_key: str | None = None,
            *,
            abrir_conversacion: bool = False,
        ) -> int | None:
            self.saved.append(lead)
            return None

    class NoopNotificationGateway(NotificationGateway):
        async def notify_lead(self, lead_data: dict[str, Any]) -> dict[str, Any]:
            return {"status": "sent", "channel": "test"}

    repo = InMemoryLeadRepo()
    use_case = SubmitLeadUseCase(repository=repo, notification_gateway=NoopNotificationGateway())

    await use_case.execute(SubmitLeadInput(name="Agustín", comment="Quiero la auditoría", lead_source=LEAD_SOURCE))

    assert len(repo.saved) == 1
    assert repo.saved[0].lead_source == LEAD_SOURCE
