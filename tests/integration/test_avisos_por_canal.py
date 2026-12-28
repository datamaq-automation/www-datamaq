"""tests/integration/test_avisos_por_canal.py — Un aviso que no salió por un canal se reintenta solo por ese canal."""

import json
import smtplib
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import patch

import httpx
import pytest
from sqlalchemy import text

from src.adapters.leads.gateways.composite_gateway import CompositeNotificationGateway
from src.adapters.leads.gateways.datamaq_hub_gateway import DatamaqHubGateway
from src.adapters.leads.gateways.email_notification_gateway import EmailNotificationGateway
from src.adapters.leads.gateways.telegram_notification_gateway import TelegramNotificationGateway
from src.application.leads.use_cases.outbox_processor import OutboxNotificationProcessor
from src.application.leads.use_cases.submit_lead import SubmitLeadInput, SubmitLeadUseCase
from src.domain.leads.ports import NotificationGateway
from src.domain.leads.services.avisos import ESPERAS_MIN, INTENTO_DE_ALARMA, MAX_INTENTOS, recibida_si_demorado
from src.infrastructure.persistence.repositories import lead_repository_mysql
from src.infrastructure.persistence.repositories.lead_repository_mysql import LeadRepositorySQL
from src.infrastructure.settings.config import config

NOMBRE, TELEFONO = "Persona Inventada", "+54 11 1111-1111"


class Canal(NotificationGateway):
    def __init__(self, nombre: str, *, anda: bool = True, alerta: bool = True) -> None:
        self.nombre = nombre
        self.anda = anda
        self.es_alerta_al_equipo = alerta
        self.error = "ConnectError"
        self.consultas = 0
        self.alarmas: list[str] = []

    async def notify_lead(self, lead_data: dict[str, object]) -> dict[str, object]:
        self.consultas += 1
        if not self.anda and not self.es_alerta_al_equipo:
            return {"status": "error", "error": self.error}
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
        self.medicion = Canal("ga4", alerta=False)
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
    assert (fila["status"], fila["attempts"], fila["error_message"]) == (
        "pending",
        1,
        "falta: telegram (ConnectionError)",
    )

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
    assert json.loads((await escena.fila())["payload"])["canales_listos"] == ["correo", "ga4"]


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
async def test_un_canal_nuevo_recibe_lo_que_nadie_recibio(escena: Escena) -> None:
    escena.canales = CompositeNotificationGateway([escena.telegram, escena.medicion])
    await escena.enviar()
    escena.canales = CompositeNotificationGateway([escena.medicion])
    await escena.reintentar()
    assert (await escena.fila())["status"] == "pending"
    escena.canales = CompositeNotificationGateway([escena.correo, escena.medicion])
    await escena.reintentar()
    assert ((await escena.fila())["status"], escena.correo.consultas, escena.medicion.consultas) == ("sent", 1, 1)


@pytest.mark.asyncio
async def test_tras_un_corte_total_tambien_se_repite_la_medicion(escena: Escena) -> None:
    for canal in (escena.correo, escena.medicion):
        canal.anda = False
    await escena.enviar()
    for canal in (escena.correo, escena.telegram, escena.medicion):
        canal.anda = True
    await escena.reintentar()
    assert ((await escena.fila())["status"], escena.medicion.consultas) == ("sent", 2)


@pytest.mark.asyncio
async def test_no_se_repite_una_medicion_que_pudo_haber_llegado(escena: Escena) -> None:
    escena.medicion.anda = False
    escena.medicion.error = "ReadTimeout"
    await escena.enviar()
    for _ in range(3):
        await escena.reintentar()
    assert (escena.telegram.consultas, escena.medicion.consultas) == (4, 1)


@pytest.mark.asyncio
async def test_la_medicion_sola_no_cierra_el_aviso_aunque_cambie_la_configuracion(escena: Escena) -> None:
    escena.correo.anda = False
    await escena.enviar()
    escena.canales = CompositeNotificationGateway([Canal("hub", alerta=False)])
    await escena.reintentar()
    assert (await escena.fila())["status"] == "pending"


@pytest.mark.asyncio
async def test_con_solo_medicion_el_aviso_se_cierra_al_entregar(escena: Escena) -> None:
    escena.medicion.anda = False
    escena.canales = CompositeNotificationGateway([escena.medicion])
    await escena.enviar()
    assert (await escena.fila())["status"] == "pending"
    escena.medicion.anda = True
    await escena.reintentar()
    assert ((await escena.fila())["status"], escena.medicion.consultas) == ("sent", 2)


@pytest.mark.asyncio
@pytest.mark.parametrize(("codigo", "pedidos"), [(503, 2), (429, 2), (500, 1), (422, 1)])
async def test_el_hub_se_repite_solo_si_es_seguro_que_no_la_guardo(escena: Escena, codigo: int, pedidos: int) -> None:
    escena.canales = CompositeNotificationGateway([escena.telegram, DatamaqHubGateway("https://hub.prueba")])
    with patch.object(httpx.AsyncClient, "post", return_value=httpx.Response(codigo)) as post:
        await escena.enviar()
        await escena.reintentar()
    assert post.call_count == pedidos


@pytest.mark.asyncio
@pytest.mark.parametrize("en_el_primer_envio", [True, False])
async def test_si_falla_anotar_el_envio_no_se_repite(escena: Escena, en_el_primer_envio: bool) -> None:
    escena.telegram.anda = en_el_primer_envio
    if not en_el_primer_envio:
        await escena.enviar()
        escena.telegram.anda = True
        await escena.sql("UPDATE lead_notifications_outbox SET attempts = :n", n=INTENTO_DE_ALARMA - 1)
    with patch.object(escena.repo, "mark_outbox_sent", side_effect=ConnectionError):
        await (escena.enviar() if en_el_primer_envio else escena.reintentar())
    enviados = (escena.correo.consultas, escena.telegram.consultas, escena.medicion.consultas)
    assert (await escena.fila())["status"] == "pending"
    assert escena.correo.alarmas == []
    await escena.reintentar()
    assert (escena.correo.consultas, escena.telegram.consultas, escena.medicion.consultas) == enviados
    assert (await escena.fila())["status"] == "sent"


@pytest.mark.asyncio
async def test_un_canal_caido_cuenta_como_falla_para_la_vigilancia(escena: Escena) -> None:
    """`partial_success` suma en `smtp_send_failures_total`, que mira `scripts/watchdog_leads.py`."""
    caso = SubmitLeadUseCase(escena.repo, CompositeNotificationGateway([escena.telegram]))
    resultado = await caso.execute(SubmitLeadInput(name=NOMBRE, comment="Consulta", phone=TELEFONO))
    assert (resultado.status, resultado.errors) == ("partial_success", ["falta: telegram (ConnectionError)"])


@pytest.mark.parametrize(("minutos", "demorado"), [(1, False), (18 * 60, True)])
def test_un_aviso_demorado_dice_cuando_llego_la_consulta(minutos: int, demorado: bool) -> None:
    ahora = datetime(2026, 12, 29, 12, 10, tzinfo=UTC)
    recibida = ahora - timedelta(minutes=minutos)
    aviso: dict[str, object] = {"recibida_en": recibida.isoformat()}
    assert recibida_si_demorado(aviso, ahora) == (recibida if demorado else None)
    assert recibida_si_demorado({}, ahora) is None


@pytest.mark.asyncio
async def test_correo_y_telegram_muestran_la_fecha_de_una_consulta_demorada() -> None:
    aviso: dict[str, object] = {"name": NOMBRE, "recibida_en": datetime(2026, 1, 5, 18, 4, tzinfo=UTC).isoformat()}
    telegram = TelegramNotificationGateway(bot_token="t", chat_id="1")
    correo = EmailNotificationGateway("smtp.prueba", 587, "u", "c", "equipo@planta.com.ar")
    with patch.object(telegram, "_send_telegram_message") as mensaje, patch.object(correo, "_send_email") as mail:
        await telegram.notify_lead(aviso)
        await correo.notify_lead(aviso)
    assert "05/01 a las 15:04" in mensaje.call_args.args[0]
    assert "05/01 a las 15:04" in mail.call_args.args[0].get_content()


@pytest.mark.asyncio
async def test_un_error_al_despedirse_no_repite_el_correo() -> None:
    correo = EmailNotificationGateway("smtp.prueba", 587, "u", "c", "equipo@planta.com.ar")
    with patch("smtplib.SMTP") as servidor:
        servidor.return_value.__exit__.side_effect = smtplib.SMTPResponseException(421, b"adios")
        assert (await correo.notify_lead({"name": NOMBRE}))["status"] == "sent"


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
