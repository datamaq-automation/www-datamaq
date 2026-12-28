"""tests/integration/test_avisos_por_canal.py — Un aviso que no salió por un canal se reintenta solo por ese canal."""

import json
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import text

from src.adapters.leads.gateways.composite_gateway import CompositeNotificationGateway
from src.application.leads.use_cases.outbox_processor import OutboxNotificationProcessor
from src.application.leads.use_cases.submit_lead import SubmitLeadInput, SubmitLeadUseCase
from src.domain.leads.ports import NotificationGateway
from src.domain.leads.services.avisos import ESPERAS_MIN, INTENTO_DE_ALARMA, MAX_INTENTOS
from src.infrastructure.persistence.repositories import lead_repository_mysql
from src.infrastructure.persistence.repositories.lead_repository_mysql import LeadRepositorySQL
from src.infrastructure.settings.config import config

NOMBRE, TELEFONO = "Persona Inventada", "+54 11 1111-1111"


class Canal(NotificationGateway):
    def __init__(self, nombre: str, *, anda: bool = True, alerta: bool = True) -> None:
        self.nombre = nombre
        self.anda = anda
        self.es_alerta_al_equipo = alerta
        self.consultas = 0
        self.alarmas: list[str] = []

    async def notify_lead(self, lead_data: dict[str, object]) -> dict[str, object]:
        self.consultas += 1
        if not self.anda:
            raise ConnectionError("caído")
        return {"status": "sent"}

    async def avisar_al_equipo(self, asunto: str, cuerpo: str, salvo: Any = ()) -> bool:
        if not self.anda:
            raise ConnectionError("caído")
        self.alarmas.append(f"{asunto}\n{cuerpo}")
        return True


class Escena:
    def __init__(self, repo: LeadRepositorySQL) -> None:
        self.repo = repo
        self.correo, self.telegram = Canal("correo"), Canal("telegram", anda=False)
        self.medicion = Canal("", alerta=False)
        self.canales = CompositeNotificationGateway([self.correo, self.telegram, self.medicion])

    async def enviar(self) -> None:
        caso = SubmitLeadUseCase(repository=self.repo, notification_gateway=self.canales)
        await caso.execute(SubmitLeadInput(name=NOMBRE, comment="Consulta", phone=TELEFONO))

    async def sql(self, sentencia: str, **valores: object) -> None:
        async with self.repo._engine.begin() as conn:  # type: ignore[reportPrivateUsage]
            await conn.execute(text(sentencia), valores)

    async def fila(self) -> dict[str, Any]:
        async with self.repo._engine.connect() as conn:  # type: ignore[reportPrivateUsage]
            return dict((await conn.execute(text("SELECT * FROM lead_notifications_outbox"))).mappings().one())

    async def reintentar(self, *, pasaron_min: int = 24 * 60) -> dict[str, int]:
        await self.sql(
            "UPDATE lead_notifications_outbox SET last_attempt_at = datetime('now', :atras)",
            atras=f"-{pasaron_min} minutes",
        )
        procesador = OutboxNotificationProcessor(self.repo, self.canales)
        return await procesador.process_pending(max_attempts=MAX_INTENTOS)


@pytest.fixture
def escena(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Escena:
    monkeypatch.setattr(config, "DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'avisos.db'}")
    monkeypatch.setattr(lead_repository_mysql, "_engine", None)
    return Escena(LeadRepositorySQL())


@pytest.mark.asyncio
async def test_se_reintenta_solo_el_canal_que_fallo(escena: Escena) -> None:
    await escena.enviar()
    fila = await escena.fila()
    assert (fila["status"], fila["attempts"], fila["error_message"]) == ("pending", 1, "falta: telegram")

    escena.telegram.anda = True
    assert await escena.reintentar() == {"processed": 1, "sent": 1, "failed": 0}
    assert (escena.correo.consultas, escena.telegram.consultas, escena.medicion.consultas) == (1, 2, 1)
    assert (await escena.fila())["status"] == "sent"


@pytest.mark.asyncio
async def test_con_todos_caidos_no_se_repite_la_medicion(escena: Escena) -> None:
    escena.correo.anda = False
    await escena.enviar()
    escena.correo.anda = True
    await escena.reintentar()
    assert (escena.correo.consultas, escena.telegram.consultas, escena.medicion.consultas) == (2, 2, 1)
    assert json.loads((await escena.fila())["payload"])["canales_pendientes"] == ["telegram"]


@pytest.mark.asyncio
async def test_una_fila_sin_la_lista_sale_por_todos(escena: Escena) -> None:
    await escena.enviar()
    await escena.sql("UPDATE lead_notifications_outbox SET payload = '{}'")
    await escena.reintentar()
    assert (escena.correo.consultas, escena.telegram.consultas) == (2, 2)


@pytest.mark.asyncio
async def test_si_el_canal_que_faltaba_ya_no_existe_se_cierra(escena: Escena) -> None:
    await escena.enviar()
    escena.canales = CompositeNotificationGateway([escena.correo, escena.medicion])
    await escena.reintentar()
    assert ((await escena.fila())["status"], escena.correo.consultas) == ("sent", 1)


@pytest.mark.asyncio
@pytest.mark.parametrize("intentos", range(1, len(ESPERAS_MIN) + 3))
async def test_espera_cada_vez_mas(escena: Escena, intentos: int) -> None:
    await escena.enviar()
    await escena.sql("UPDATE lead_notifications_outbox SET attempts = :n", n=intentos)
    espera = ESPERAS_MIN[min(intentos, len(ESPERAS_MIN)) - 1]
    assert (await escena.reintentar(pasaron_min=espera - 1))["processed"] == 0
    assert (await escena.reintentar(pasaron_min=espera))["processed"] == 1


def test_los_plazos_que_dice_la_documentacion() -> None:
    def minuto(intento: int) -> int:
        return sum(ESPERAS_MIN[min(n, len(ESPERAS_MIN)) - 1] for n in range(1, intento))

    assert minuto(INTENTO_DE_ALARMA) == 53
    assert 23 * 60 < minuto(MAX_INTENTOS) <= 24 * 60


@pytest.mark.asyncio
async def test_avisa_dos_veces_por_el_canal_que_anda_y_sin_datos(escena: Escena) -> None:
    await escena.enviar()
    alarmas: list[int] = []
    for intento in range(2, MAX_INTENTOS + 1):
        antes = len(escena.correo.alarmas)
        await escena.reintentar()
        alarmas += [intento] * (len(escena.correo.alarmas) - antes)
    assert alarmas == [INTENTO_DE_ALARMA, MAX_INTENTOS]
    fila = await escena.fila()
    assert fila["status"] == "failed"
    assert escena.correo.consultas == 1
    primera, ultima = escena.correo.alarmas
    assert "Se sigue intentando" in primera
    assert "No se intenta más" in ultima
    for alarma in (primera, ultima):
        assert fila["lead_id"] in alarma
        assert "telegram" in alarma
        assert NOMBRE not in alarma
        assert TELEFONO not in alarma


@pytest.mark.asyncio
async def test_sin_ningun_canal_la_alarma_queda_en_el_registro(
    escena: Escena, caplog: pytest.LogCaptureFixture
) -> None:
    escena.correo.anda = False
    await escena.enviar()
    await escena.sql("UPDATE lead_notifications_outbox SET attempts = :n", n=INTENTO_DE_ALARMA - 1)
    await escena.reintentar()
    assert "no hay otro canal para avisarlo" in caplog.text
    assert escena.correo.alarmas == []


def test_el_estado_se_calcula_antes_de_sumar_el_intento() -> None:
    """MySQL asigna en orden; SQLite no, y por eso las demás pruebas no lo ven."""
    sentencia = str(lead_repository_mysql._MARK_OUTBOX_FAILED_SQL)  # type: ignore[reportPrivateUsage]
    assert sentencia.index("status =") < sentencia.index("attempts = attempts + 1")
