"""tests/integration/test_chat_avisos_diferidos.py — El robot contesta sin esperar los avisos de la consulta."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio
import threading
from datetime import UTC, datetime
from email.message import EmailMessage
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest

from src.adapters.chat.gateways.responder_por_reglas import ResponderPorReglas
from src.adapters.leads.gateways.email_notification_gateway import EmailNotificationGateway
from src.application.chat.dtos.chatwoot_dto import EntradaChat
from src.application.chat.use_cases.atender_mensaje import AtenderMensaje
from src.application.leads.use_cases.outbox_processor import OutboxNotificationProcessor
from src.application.leads.use_cases.submit_lead import SubmitLeadInput
from src.infrastructure.composicion import chat as composicion
from src.infrastructure.composicion.leads import crear_submit_lead
from src.infrastructure.composicion.segundo_plano import SegundoPlano, segundo_plano
from src.infrastructure.persistence.repositories import lead_repository_mysql
from src.infrastructure.persistence.repositories.lead_repository_mysql import LeadRepositorySQL
from src.infrastructure.settings.config import config

pytestmark = pytest.mark.asyncio

SALUDO = EntradaChat(12, "54", "Hola", {}, desde_seleccion=False)
ENTRADA = EntradaChat(12, "55", "ana@example.test", {}, desde_seleccion=False)
CONSULTA = SubmitLeadInput(name="Ana", comment="Consulta", email="ana@example.test", submission_key="chatwoot-12")


class CorreoLento(EmailNotificationGateway):
    """El envío no termina hasta que la prueba lo permite."""

    def __init__(self) -> None:
        super().__init__("smtp.example.test", 587, "robot@example.test", "x", "equipo@example.test")
        self.puede_terminar = threading.Event()
        self.enviados: list[EmailMessage] = []

    def _send_email(self, msg: EmailMessage) -> None:
        assert self.puede_terminar.wait(timeout=10)
        self.enviados.append(msg)


@pytest.fixture(autouse=True)
def base(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'leads.db'}")
    monkeypatch.setattr(lead_repository_mysql, "_engine", None)


async def test_contesta_sin_esperar_un_correo_lento_y_lo_manda_una_sola_vez() -> None:
    repo, correo, plano, chat = LeadRepositorySQL(), CorreoLento(), SegundoPlano(), AsyncMock()
    robot = AtenderMensaje(
        ResponderPorReglas(), chat, crear_submit_lead(repo, correo, plano.lanzar), lambda: datetime.now(UTC), cuenta="1"
    )
    try:
        assert await robot.ejecutar(SALUDO) == "saludado"
        chat.enviar.reset_mock()
        assert await asyncio.wait_for(robot.ejecutar(ENTRADA), timeout=5) == "respondido"
        assert chat.enviar.await_count
        assert not correo.enviados
        # La consulta y su aviso pendiente ya están guardados.
        assert len(await repo.get_pending_outbox()) == 1
    finally:
        correo.puede_terminar.set()
    await plano.esperar()
    assert len(correo.enviados) == 1
    assert await repo.get_pending_outbox() == []


async def test_el_chat_del_sitio_difiere_los_avisos(monkeypatch: pytest.MonkeyPatch) -> None:
    armar = Mock(return_value=AsyncMock())
    monkeypatch.setattr(composicion, "crear_submit_lead", armar)
    monkeypatch.setattr(config, "CHAT_BOT_HABILITADO", True)
    composicion.obtener_controlador_chat.cache_clear()
    try:
        assert composicion.obtener_controlador_chat() is not None
    finally:
        composicion.obtener_controlador_chat.cache_clear()
    assert armar.call_args.args[2] == segundo_plano.lanzar


async def test_si_el_proceso_se_corta_antes_de_avisar_lo_manda_el_reintento() -> None:
    repo, correo = LeadRepositorySQL(), CorreoLento()
    correo.puede_terminar.set()
    # Un corte: el trabajo diferido nunca corre.
    resultado = await crear_submit_lead(repo, correo, lambda trabajo: trabajo.close()).execute(CONSULTA)
    assert resultado.status == "success"
    assert not correo.enviados
    for _ in range(2):
        await OutboxNotificationProcessor(repo, correo).process_pending()
    assert len(correo.enviados) == 1


async def test_si_la_base_falla_el_aviso_se_espera_porque_es_el_unico_registro() -> None:
    repo, correo, diferidos = AsyncMock(), CorreoLento(), list[object]()
    correo.puede_terminar.set()
    repo.save_with_outbox.side_effect = RuntimeError("sin base")
    resultado = await crear_submit_lead(repo, correo, diferidos.append).execute(CONSULTA)
    assert resultado.status == "retry_required"
    assert len(correo.enviados) == 1
    assert not diferidos


async def test_el_formulario_sigue_esperando_el_aviso() -> None:
    repo, correo = LeadRepositorySQL(), CorreoLento()
    correo.puede_terminar.set()
    resultado = await crear_submit_lead(repo, correo).execute(CONSULTA)
    assert resultado.notifications
    assert len(correo.enviados) == 1
    assert await repo.get_pending_outbox() == []


async def test_un_trabajo_fallido_no_registra_datos_personales(caplog: pytest.LogCaptureFixture) -> None:
    async def romper() -> None:
        raise RuntimeError("ana@example.test")

    plano = SegundoPlano()
    plano.lanzar(romper())
    await plano.esperar()
    assert "[SegundoPlano] Trabajo fallido: RuntimeError" in caplog.text
    assert "ana@example.test" not in caplog.text
