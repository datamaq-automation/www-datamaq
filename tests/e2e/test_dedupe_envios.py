"""tests/e2e/test_dedupe_envios.py — Deduplicación de envíos por clave de envío y respaldo por negocio.

Decisión 2026-11-23: el formulario manda una clave UUID v4 (submissionKey) que se reutiliza en los reintentos.
La clave se inserta en la misma transacción que el lead y su fila de outbox. Si ya existe, el envío responde
"duplicate" y no notifica de nuevo. Sin clave, se usa el respaldo por correo y teléfono en 10 minutos.
"""

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from src.application.leads.dtos.lead_dto import ContactSubmitPayload
from src.application.leads.use_cases.submit_lead import SubmitLeadInput, SubmitLeadUseCase
from src.domain.leads.entities import Lead
from src.domain.leads.ports import LeadRepository, NotificationGateway
from src.domain.leads.value_objects import ContactInfo, DuplicateSubmissionError
from src.infrastructure.fastapi.app import app
from src.infrastructure.fastapi.dependencies import get_lead_repository, get_notification_gateway
from src.infrastructure.persistence.repositories import lead_repository_mysql
from src.infrastructure.persistence.repositories.lead_repository_mysql import LeadRepositorySQL
from src.infrastructure.settings.config import config

CLAVE_A = "3f2b8c1e-4d5a-4b6c-8d7e-9f0a1b2c3d4e"
CLAVE_B = "a1b2c3d4-e5f6-4a7b-8c9d-0e1f2a3b4c5d"
CLAVE_V1_INVALIDA = "123e4567-e89b-12d3-a456-426614174000"  # versión 1, no v4


class RepositorioEnMemoria(LeadRepository):
    """Doble del repositorio con la misma semántica atómica: un fallo de COMMIT no deja nada guardado."""

    def __init__(self) -> None:
        self.leads: list[Lead] = []
        self.outbox: list[dict[str, Any]] = []
        self.claves: dict[str, tuple[str, datetime]] = {}
        self.falla_commit = False
        self._ultimo_outbox = 0

    async def save(self, lead: Lead) -> None:
        self.leads.append(lead)

    async def save_with_outbox(
        self,
        lead: Lead,
        notification_payload: dict[str, Any],
        channel: str = "telegram",
        submission_key: str | None = None,
        *,
        abrir_conversacion: bool = False,
    ) -> int | None:
        if submission_key is not None and submission_key in self.claves:
            raise DuplicateSubmissionError(self.claves[submission_key][0])
        if self.falla_commit:
            raise RuntimeError("COMMIT rechazado")
        self.leads.append(lead)
        self._ultimo_outbox += 1
        self.outbox.append({"id": self._ultimo_outbox, "status": "pending", "lead_id": str(lead.id)})
        if submission_key is not None:
            self.claves[submission_key] = (str(lead.id), lead.created_at)
        return self._ultimo_outbox

    async def mark_outbox_sent(self, outbox_id: int) -> None:
        for fila in self.outbox:
            if fila["id"] == outbox_id:
                fila["status"] = "sent"

    async def mark_outbox_failed(
        self, outbox_id: int, error_message: str, max_attempts: int = 5, payload: dict[str, object] | None = None
    ) -> None:
        return None

    async def find_recent_contacts(self, since: datetime) -> list[tuple[str, str | None, str | None]]:
        return [
            (str(lead.id), lead.contact.email, lead.contact.phone) for lead in self.leads if lead.created_at >= since
        ]

    async def purge_submission_keys(self, older_than: datetime) -> int:
        viejas = [clave for clave, (_, creada) in self.claves.items() if creada < older_than]
        for clave in viejas:
            del self.claves[clave]
        return len(viejas)


class NotificadorDoble(NotificationGateway):
    def __init__(self, fallos: int = 0) -> None:
        self.fallos_restantes = fallos
        self.llamadas = 0

    async def notify_lead(self, lead_data: dict[str, Any]) -> dict[str, Any]:
        self.llamadas += 1
        if self.fallos_restantes > 0:
            self.fallos_restantes -= 1
            raise ConnectionError("telegram caído")
        return {"status": "sent", "channel": "telegram"}


def _entrada(
    clave: str | None = CLAVE_A,
    email: str | None = "ana@example.com",
    phone: str | None = "11 5555-0000",
) -> SubmitLeadInput:
    return SubmitLeadInput(
        name="Ana Prueba",
        comment="Quiero una consulta de factura",
        email=email,
        phone=phone,
        submission_key=clave,
    )


@pytest.mark.asyncio
async def test_clave_nueva_procesa_y_notifica_una_vez() -> None:
    repo = RepositorioEnMemoria()
    notificador = NotificadorDoble()
    caso = SubmitLeadUseCase(repository=repo, notification_gateway=notificador)

    resultado = await caso.execute(_entrada())

    assert resultado.status == "success"
    assert len(repo.leads) == 1
    assert len(repo.claves) == 1
    assert notificador.llamadas == 1


@pytest.mark.asyncio
async def test_reintento_con_misma_clave_tras_fallo_de_base_se_procesa_como_nuevo() -> None:
    repo = RepositorioEnMemoria()
    notificador = NotificadorDoble()
    caso = SubmitLeadUseCase(repository=repo, notification_gateway=notificador)

    repo.falla_commit = True
    primero = await caso.execute(_entrada())
    assert primero.status == "retry_required"
    assert repo.claves == {}  # el fallo no dejó la clave

    repo.falla_commit = False
    reintento = await caso.execute(_entrada())

    assert reintento.status == "success"
    assert reintento.status != "duplicate"
    assert len(repo.leads) == 1
    assert len(repo.claves) == 1


@pytest.mark.asyncio
async def test_reintento_tras_exito_responde_duplicate_sin_notificar() -> None:
    repo = RepositorioEnMemoria()
    notificador = NotificadorDoble()
    caso = SubmitLeadUseCase(repository=repo, notification_gateway=notificador)

    original = await caso.execute(_entrada())
    reintento = await caso.execute(_entrada())

    assert original.status == "success"
    assert reintento.status == "duplicate"
    assert reintento.lead_id == original.lead_id
    assert notificador.llamadas == 1
    assert len(repo.leads) == 1


@pytest.mark.asyncio
async def test_notificacion_fallida_deja_outbox_pendiente_y_el_reintento_no_vuelve_a_notificar() -> None:
    """Caso clave: la base confirmó, la notificación falló. El worker envía la alerta; el reintento no duplica."""
    repo = RepositorioEnMemoria()
    notificador = NotificadorDoble(fallos=1)
    caso = SubmitLeadUseCase(repository=repo, notification_gateway=notificador)

    primero = await caso.execute(_entrada())
    assert primero.status == "partial_success"
    assert repo.outbox[0]["status"] == "pending"

    reintento = await caso.execute(_entrada())

    assert reintento.status == "duplicate"
    assert notificador.llamadas == 1  # el reintento no llamó al gateway
    assert repo.outbox[0]["status"] == "pending"  # la alerta sigue en el outbox para el worker


@pytest.mark.asyncio
async def test_respaldo_sin_clave_detecta_mismo_correo_y_telefono_en_ventana() -> None:
    repo = RepositorioEnMemoria()
    notificador = NotificadorDoble()
    caso = SubmitLeadUseCase(repository=repo, notification_gateway=notificador)

    await caso.execute(_entrada(clave=None, email="Ana@Example.com", phone="11 5555-0000"))
    reintento = await caso.execute(_entrada(clave=None, email="ana@example.com", phone="+54 11 5555 0000"))

    assert reintento.status == "duplicate"
    assert notificador.llamadas == 1
    assert len(repo.leads) == 1


@pytest.mark.asyncio
async def test_respaldo_sin_clave_no_marca_duplicado_si_el_telefono_cambia() -> None:
    repo = RepositorioEnMemoria()
    notificador = NotificadorDoble()
    caso = SubmitLeadUseCase(repository=repo, notification_gateway=notificador)

    await caso.execute(_entrada(clave=None, phone="11 5555-0000"))
    otra = await caso.execute(_entrada(clave=None, phone="11 4444-1111"))

    assert otra.status == "success"
    assert notificador.llamadas == 2


@pytest.mark.asyncio
async def test_respaldo_sin_clave_fuera_de_ventana_procesa_como_nuevo() -> None:
    repo = RepositorioEnMemoria()
    notificador = NotificadorDoble()
    caso = SubmitLeadUseCase(repository=repo, notification_gateway=notificador)

    await caso.execute(_entrada(clave=None))
    repo.leads[0].created_at = datetime.now(UTC) - timedelta(minutes=11)
    nuevo = await caso.execute(_entrada(clave=None))

    assert nuevo.status == "success"
    assert notificador.llamadas == 2


@pytest.mark.asyncio
async def test_con_clave_no_se_aplica_el_respaldo_por_negocio() -> None:
    repo = RepositorioEnMemoria()
    notificador = NotificadorDoble()
    caso = SubmitLeadUseCase(repository=repo, notification_gateway=notificador)

    await caso.execute(_entrada(clave=CLAVE_A))
    otra_solicitud = await caso.execute(_entrada(clave=CLAVE_B))

    assert otra_solicitud.status == "success"
    assert notificador.llamadas == 2


@pytest.mark.asyncio
async def test_purga_borra_claves_viejas_y_la_clave_purgada_se_procesa_como_nueva() -> None:
    repo = RepositorioEnMemoria()
    notificador = NotificadorDoble()
    caso = SubmitLeadUseCase(repository=repo, notification_gateway=notificador)

    await caso.execute(_entrada(clave=CLAVE_A))
    await caso.execute(_entrada(clave=CLAVE_B, email="otra@example.com", phone="11 1111-2222"))
    repo.claves[CLAVE_A] = (repo.claves[CLAVE_A][0], datetime.now(UTC) - timedelta(days=31))

    borradas = await repo.purge_submission_keys(datetime.now(UTC) - timedelta(days=30))

    assert borradas == 1
    assert CLAVE_A not in repo.claves
    assert CLAVE_B in repo.claves
    reenvio = await caso.execute(_entrada(clave=CLAVE_A, email="ana@example.com"))
    assert reenvio.status == "success"


def test_clave_con_formato_no_v4_se_rechaza_en_el_dto() -> None:
    with pytest.raises(ValidationError):
        ContactSubmitPayload.model_validate({"name": "Ana", "comment": "Consulta", "submissionKey": "no-es-uuid"})
    with pytest.raises(ValidationError):
        ContactSubmitPayload.model_validate({"name": "Ana", "comment": "Consulta", "submissionKey": CLAVE_V1_INVALIDA})


def test_clave_uuid_v4_valida_pasa_el_dto() -> None:
    payload = ContactSubmitPayload.model_validate(
        {"name": "Ana", "comment": "Consulta", "phone": "1155550000", "submissionKey": CLAVE_A}
    )
    assert payload.submissionKey == CLAVE_A


@pytest.mark.asyncio
async def test_endpoint_responde_422_con_clave_invalida() -> None:
    repo = RepositorioEnMemoria()
    app.dependency_overrides[get_lead_repository] = lambda: repo
    app.dependency_overrides[get_notification_gateway] = lambda: NotificadorDoble()
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            response = await ac.post(
                "/api/v1/contact",
                json={
                    "name": "Ana Prueba",
                    "comment": "Quiero una consulta de factura",
                    "email": "ana@example.com",
                    "captchaToken": "",
                    "submissionKey": "no-es-uuid",
                },
            )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 422
    assert repo.leads == []


@pytest.mark.asyncio
async def test_endpoint_reintento_con_misma_clave_responde_200_duplicate() -> None:
    repo = RepositorioEnMemoria()
    notificador = NotificadorDoble()
    app.dependency_overrides[get_lead_repository] = lambda: repo
    app.dependency_overrides[get_notification_gateway] = lambda: notificador
    cuerpo = {
        "name": "Ana Prueba",
        "comment": "Quiero una consulta de factura",
        "email": "ana@example.com",
        "captchaToken": "",
        "submissionKey": CLAVE_A,
    }
    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            primera = await ac.post("/api/v1/contact", json=cuerpo)
            segunda = await ac.post("/api/v1/contact", json=cuerpo)
    finally:
        app.dependency_overrides.clear()

    assert primera.status_code == 201
    assert segunda.status_code == 200
    assert segunda.json()["submitStatus"] == "duplicate"
    assert notificador.llamadas == 1


@pytest.fixture
def repo_sqlite(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> LeadRepositorySQL:
    monkeypatch.setattr(config, "DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'dedupe.db'}")
    monkeypatch.setattr(lead_repository_mysql, "_engine", None)
    return LeadRepositorySQL()


def _lead_sqlite() -> Lead:
    contacto = ContactInfo(name="Ing. Prueba", email="prueba@example.com", phone="1155550000", company="Planta SA")
    return Lead.create(contact=contacto, comment="Quiero una consulta de factura")


@pytest.mark.asyncio
async def test_sqlite_clave_repetida_lanza_duplicado_y_no_inserta_segundo_lead(repo_sqlite: LeadRepositorySQL) -> None:
    primero = _lead_sqlite()
    await repo_sqlite.save_with_outbox(primero, {"lead_id": str(primero.id)}, submission_key=CLAVE_A)

    segundo = _lead_sqlite()
    with pytest.raises(DuplicateSubmissionError) as error:
        await repo_sqlite.save_with_outbox(segundo, {"lead_id": str(segundo.id)}, submission_key=CLAVE_A)

    assert error.value.lead_id == str(primero.id)
    recientes = await repo_sqlite.find_recent_contacts(datetime.now(UTC) - timedelta(hours=1))
    assert [lead_id for lead_id, _, _ in recientes] == [str(primero.id)]


@pytest.mark.asyncio
async def test_sqlite_purga_borra_la_clave_y_permite_procesarla_otra_vez(repo_sqlite: LeadRepositorySQL) -> None:
    lead = _lead_sqlite()
    await repo_sqlite.save_with_outbox(lead, {"lead_id": str(lead.id)}, submission_key=CLAVE_A)

    borradas = await repo_sqlite.purge_submission_keys(datetime.now(UTC) + timedelta(days=1))
    assert borradas == 1

    otro = _lead_sqlite()
    outbox_id = await repo_sqlite.save_with_outbox(otro, {"lead_id": str(otro.id)}, submission_key=CLAVE_A)
    assert outbox_id is not None
