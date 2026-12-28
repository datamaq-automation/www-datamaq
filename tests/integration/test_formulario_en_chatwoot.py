"""tests/integration/test_formulario_en_chatwoot.py — Cada consulta del formulario abre una conversación en Chatwoot."""
# SPDX-License-Identifier: AGPL-3.0-or-later
# Repositorio real sobre SQLite y Chatwoot simulado. Las carreras se prueban en tests/integration/mysql.

import asyncio
import inspect
import json
import logging
from collections.abc import AsyncGenerator, Callable
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import text

from src.adapters.leads.gateways.chatwoot_crm_gateway import ChatwootCrmGateway
from src.adapters.leads.gateways.email_notification_gateway import ConsoleNotificationGateway
from src.adapters.leads.gateways.nota_crm import como_texto
from src.application.leads.use_cases.abrir_conversaciones import AbrirConversaciones
from src.application.leads.use_cases.outbox_processor import OutboxNotificationProcessor
from src.application.leads.use_cases.submit_lead import SubmitLeadInput
from src.domain.leads.entities import ConsultaParaCrm, VinculoCrm
from src.domain.leads.exceptions import CrmInciertoError, CrmNoDisponibleError
from src.domain.leads.ports import NotificationGateway
from src.domain.leads.services.avisos import MAX_INTENTOS
from src.infrastructure.composicion.leads import crear_abrir_conversaciones, crear_submit_lead
from src.infrastructure.fastapi import middleware
from src.infrastructure.fastapi.app import (
    PASE_AL_APAGAR_S,
    _terminar_antes_de_apagar,  # pyright: ignore[reportPrivateUsage]
    app,
)
from src.infrastructure.fastapi.dependencies import get_notification_gateway
from src.infrastructure.persistence.repositories.consultas_crm_repository import ConsultasCrmRepositorySQL
from src.infrastructure.persistence.repositories.lead_repository_mysql import (
    LeadRepositorySQL,
    cerrar_engine,
    engine_compartido,
)
from src.infrastructure.settings.config import config

pytestmark = pytest.mark.asyncio

API = "http://127.0.0.1:3000"
"""Una dirección interna del servidor, sin HTTPS: DevOps puede usarla."""
CORREO = "ana@planta.com.ar"
CONSULTA = SubmitLeadInput(
    name="Ana Pérez",
    comment="Quiero bajar la potencia contratada.",
    email=CORREO,
    phone="11 5555-0000",
    company="Planta SA",
    page_location="https://datamaq.com.ar/contact?gclid=clic-1",
    gclid="clic-1",
)
SOLO_TELEFONO = SubmitLeadInput(name="Beto", comment="Llamame", phone="11 4444-0000")


class Chatwoot:
    """Contesta como la API v4.21.0 y guarda lo que recibe. `conversacion` y `contacto` cambian una respuesta."""

    def __init__(self) -> None:
        self.pedidos: list[httpx.Request] = []
        self.contacto: Callable[[dict[str, Any]], httpx.Response] = lambda c: httpx.Response(
            200, json={"id": 7, "email": c.get("email")}
        )
        self.conversacion: Callable[[], httpx.Response] = lambda: httpx.Response(200, json={"id": 31})

    def __call__(self, pedido: httpx.Request) -> httpx.Response:
        self.pedidos.append(pedido)
        return self.contacto(json.loads(pedido.content)) if "/public/" in pedido.url.path else self.conversacion()

    def cuerpos(self, parte: str) -> list[dict[str, Any]]:
        return [json.loads(p.content) for p in self.pedidos if p.url.path.endswith(parte)]


@pytest_asyncio.fixture(autouse=True)
async def _base(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AsyncGenerator[None]:
    monkeypatch.setattr(config, "DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'crm.db'}")
    await cerrar_engine()
    yield
    await cerrar_engine()


@pytest.fixture
def chatwoot() -> Chatwoot:
    return Chatwoot()


@pytest.fixture
def abrir(chatwoot: Chatwoot) -> AbrirConversaciones:
    transporte = httpx.MockTransport(chatwoot)
    crm = ChatwootCrmGateway(API, "3", "clave-del-robot", "bandeja", 12, transporte=transporte)
    return AbrirConversaciones(ConsultasCrmRepositorySQL(engine_compartido()), crm)


async def _enviar(consulta: SubmitLeadInput = CONSULTA, *, abrir_conversacion: bool = True) -> str:
    avisos: NotificationGateway = ConsoleNotificationGateway()
    caso = crear_submit_lead(LeadRepositorySQL(), avisos, abrir_conversacion=abrir_conversacion)
    return (await caso.execute(consulta)).lead_id.removeprefix("lead_")


async def _sql(sentencia: str) -> list[dict[str, Any]]:
    async with engine_compartido().begin() as conexion:
        resultado = await conexion.execute(text(sentencia))
        return [dict(f) for f in resultado.mappings()] if resultado.returns_rows else []


async def _filas() -> list[dict[str, Any]]:
    return await _sql("SELECT * FROM lead_notifications_outbox WHERE channel = 'chatwoot'")


async def _envejecer(tiempo: str) -> None:
    await _sql(
        f"UPDATE lead_notifications_outbox SET created_at = datetime(created_at, '-{tiempo}'),"  # noqa: S608
        f" last_attempt_at = datetime(last_attempt_at, '-{tiempo}')"
    )


async def test_con_correo_abre_la_conversacion_con_una_nota_privada(
    chatwoot: Chatwoot, abrir: AbrirConversaciones
) -> None:
    lead_id = await _enviar()
    await abrir.ejecutar()

    [contacto] = chatwoot.cuerpos("/contacts")
    secreto = contacto.pop("source_id")
    assert len(secreto) == 64
    assert lead_id not in secreto, "El visitante conoce el número de su consulta"
    assert contacto == {"name": "Ana Pérez", "email": CORREO}
    [conversacion] = chatwoot.cuerpos("/conversations")
    nota = conversacion.pop("message")
    assert conversacion == {
        "inbox_id": 12,
        "contact_id": 7,
        "status": "open",
        "additional_attributes": {"mail_subject": "Tu consulta a DataMaq"},
        "custom_attributes": {"consulta_id": lead_id},
    }
    assert nota["private"] is True
    assert "Quiero bajar la potencia contratada." in nota["content"]
    assert "clic-1" not in nota["content"]
    [publico, privado] = chatwoot.pedidos
    assert str(publico.url) == f"{API}/public/api/v1/inboxes/bandeja/contacts"
    assert "api_access_token" not in publico.headers
    assert str(privado.url) == f"{API}/api/v1/accounts/3/conversations"
    assert privado.headers["api_access_token"] == "clave-del-robot"


async def test_con_solo_telefono_la_nota_dice_como_contestar(chatwoot: Chatwoot, abrir: AbrirConversaciones) -> None:
    await _enviar(SOLO_TELEFONO)
    await abrir.ejecutar()
    [contacto] = chatwoot.cuerpos("/contacts")
    assert "email" not in contacto
    [conversacion] = chatwoot.cuerpos("/conversations")
    assert conversacion["source_id"] == contacto["source_id"]
    assert conversacion["message"]["content"].startswith("Contestar por teléfono")
    assert "11 4444-0000" in conversacion["message"]["content"]


async def test_el_numero_de_conversacion_queda_en_la_base_y_no_se_repite(
    chatwoot: Chatwoot, abrir: AbrirConversaciones
) -> None:
    lead_id = await _enviar()
    await abrir.ejecutar()
    await _envejecer("1 hour")
    await abrir.ejecutar()
    [fila] = await _filas()
    assert (fila["lead_id"], fila["status"]) == (lead_id, "sent")
    assert json.loads(fila["payload"]) == {"cuenta": "3", "contacto": 7, "conversacion": 31}
    assert len(chatwoot.cuerpos("/conversations")) == 1


async def test_apagado_no_deja_nada_pendiente(monkeypatch: pytest.MonkeyPatch) -> None:
    await _enviar(abrir_conversacion=False)
    assert await _filas() == []
    monkeypatch.setattr(config, "CHATWOOT_FORMULARIO_INBOX_ID", 0)
    assert crear_abrir_conversaciones() is None


async def test_encendido_a_medias_no_arranca_y_dice_que_falta(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "CHATWOOT_FORMULARIO_INBOX_ID", 12)
    monkeypatch.setattr(config, "CHATWOOT_API_URL", API)
    monkeypatch.setattr(config, "CHATWOOT_ACCOUNT_ID", "3")
    monkeypatch.setattr(config, "CHATWOOT_INBOX_IDENTIFIER", "bandeja")
    monkeypatch.setattr(config, "CHATWOOT_BOT_TOKEN", "")
    assert crear_abrir_conversaciones() is None
    assert config.faltan_para_formulario_en_chatwoot() == ["CHATWOOT_BOT_TOKEN"]
    monkeypatch.setattr(config, "CHATWOOT_BOT_TOKEN", "clave")
    assert crear_abrir_conversaciones() is not None


async def test_duplicados_y_descartes_no_abren_conversacion() -> None:
    await _enviar()
    await _enviar()
    await _enviar(SubmitLeadInput(name="Caro", comment="x", phone="11 3333-0000", qualification_status="descartado"))
    await _enviar(SubmitLeadInput(name="Robot", comment="x", phone="11 2222-0000", honeypot="lleno"))
    assert len(await _filas()) == 1


async def test_los_avisos_no_toman_estas_filas() -> None:
    await _enviar()
    await _sql("UPDATE lead_notifications_outbox SET status = 'sent' WHERE channel <> 'chatwoot'")
    procesador = OutboxNotificationProcessor(LeadRepositorySQL(), ConsoleNotificationGateway())
    assert (await procesador.process_pending())["processed"] == 0


async def test_sin_canales_de_aviso_se_abandona_sin_tocar_la_conversacion(
    chatwoot: Chatwoot, abrir: AbrirConversaciones
) -> None:
    await _enviar()
    await abrir.ejecutar()
    pedidos = len(chatwoot.pedidos)
    procesador = OutboxNotificationProcessor(LeadRepositorySQL(), ConsoleNotificationGateway())
    await _sql("UPDATE lead_notifications_outbox SET status = 'pending', attempts = 1 WHERE channel <> 'chatwoot'")
    for _ in range(MAX_INTENTOS - 1):
        await _sql(
            "UPDATE lead_notifications_outbox SET last_attempt_at = datetime('now', '-1 day') WHERE channel <> 'chatwoot'"
        )
        assert (await procesador.process_pending(max_attempts=MAX_INTENTOS))["failed"] == 1
        await abrir.ejecutar()
    assert (await procesador.process_pending(max_attempts=MAX_INTENTOS))["processed"] == 0
    assert len(chatwoot.pedidos) == pedidos
    assert (await _filas())[0]["status"] == "sent"


def _cortar(error: type[httpx.TransportError]) -> httpx.Response:
    raise error("corte")


@pytest.mark.parametrize("falla", [httpx.ConnectError, httpx.ConnectTimeout, 401, 404, 429, 503])
async def test_si_es_seguro_que_no_se_creo_reintenta(
    falla: type[httpx.TransportError] | int, chatwoot: Chatwoot, abrir: AbrirConversaciones
) -> None:
    await _enviar()
    chatwoot.conversacion = lambda: httpx.Response(falla) if isinstance(falla, int) else _cortar(falla)
    await abrir.ejecutar()
    assert (await _filas())[0]["status"] == "crm_pending"
    chatwoot.conversacion = lambda: httpx.Response(200, json={"id": 31})
    antes = len(chatwoot.pedidos)
    await abrir.ejecutar()
    assert len(chatwoot.pedidos) == antes, "Espera cinco minutos entre intentos"
    await _envejecer("6 minutes")
    await abrir.ejecutar()
    assert (await _filas())[0]["status"] == "sent"


@pytest.mark.parametrize("falla", [httpx.ReadTimeout, httpx.RemoteProtocolError, 500, 502, 504, "html"])
async def test_si_pudo_haberse_creado_no_repite(
    falla: type[httpx.TransportError] | int | str,
    chatwoot: Chatwoot,
    abrir: AbrirConversaciones,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def conversacion() -> httpx.Response:
        if falla == "html":
            return httpx.Response(200, text="<html>mantenimiento</html>")
        return httpx.Response(falla) if isinstance(falla, int) else _cortar(falla)  # type: ignore[arg-type]

    lead_id = await _enviar()
    chatwoot.conversacion = conversacion
    with caplog.at_level(logging.INFO, logger="src.application.leads.use_cases.abrir_conversaciones"):
        caplog.clear()
        await abrir.ejecutar()
        await _envejecer("6 minutes")
        await abrir.ejecutar()
    assert len(chatwoot.cuerpos("/conversations")) == 1
    assert (await _filas())[0]["status"] == "crm_uncertain"
    [error] = [r.getMessage() for r in caplog.records if r.levelno == logging.ERROR]
    assert lead_id in error
    assert not any(dato in error for dato in (CORREO, "Ana", "5555", "potencia"))


async def test_un_contacto_con_otro_correo_no_recibe_la_respuesta(
    chatwoot: Chatwoot, abrir: AbrirConversaciones
) -> None:
    await _enviar()
    chatwoot.contacto = lambda _c: httpx.Response(200, json={"id": 9, "email": "otra@persona.com"})
    await abrir.ejecutar()
    assert chatwoot.cuerpos("/conversations") == []
    assert (await _filas())[0]["status"] == "failed"


async def test_si_se_corta_al_crearla_queda_incierta_y_a_las_24_horas_falla(
    chatwoot: Chatwoot, abrir: AbrirConversaciones
) -> None:
    await _enviar()
    await _enviar(SOLO_TELEFONO)
    await _sql(
        "UPDATE lead_notifications_outbox SET status = 'crm_sending', last_attempt_at = CURRENT_TIMESTAMP"
        " WHERE id = (SELECT MIN(id) FROM lead_notifications_outbox WHERE channel = 'chatwoot')"
    )
    await _envejecer("25 hours")
    await abrir.ejecutar()
    assert [f["status"] for f in await _filas()] == ["crm_uncertain", "failed"]
    assert chatwoot.pedidos == []


@pytest.mark.parametrize("estado", ["sent", "crm_uncertain", "failed"])
async def test_la_fila_nunca_tiene_datos_de_la_persona_y_conserva_la_conversacion(
    estado: str, chatwoot: Chatwoot, abrir: AbrirConversaciones
) -> None:
    lead_id = await _enviar()
    respuesta = {"sent": httpx.Response(200, json={"id": 31}), "failed": httpx.Response(422, text=CORREO)}
    chatwoot.conversacion = lambda: respuesta.get(estado, httpx.Response(500, text=CORREO))
    await abrir.ejecutar()
    [antes] = await _filas()
    assert antes["status"] == estado
    volcado = json.dumps(antes, default=str)
    assert not any(dato in volcado for dato in (CORREO, "Ana", "5555", "Planta", "potencia", "clic-1"))

    repositorio = LeadRepositorySQL()
    [registro] = await _sql("SELECT created_at FROM leads")
    assert await repositorio.anonimizar([lead_id], datetime.fromisoformat(registro["created_at"])) == 1
    assert (await _filas())[0]["payload"] == antes["payload"]
    assert json.loads(antes["payload"])["contacto"] == 7, "El contacto existe aunque la conversación haya fallado"
    [aviso] = await _sql("SELECT payload FROM lead_notifications_outbox WHERE channel = 'telegram'")
    assert aviso["payload"] == "{}"


async def test_una_consulta_ya_anonimizada_no_se_manda(chatwoot: Chatwoot, abrir: AbrirConversaciones) -> None:
    await _enviar()
    await _sql("UPDATE leads SET anonymized_at = CURRENT_TIMESTAMP")
    await abrir.ejecutar()
    assert chatwoot.pedidos == []


@pytest.mark.parametrize(
    ("escrito", "mostrado"),
    [
        ("{{ contact.email }}", "{ { contact.email }}"),
        ("{{{x}}} {% raw %}", "{ { {x}}} { % raw %}"),
        ("[@yo](mention://user/1/yo)", r"\[@yo\]\(mention: //user/1/yo\)"),
        ("# título\n- uno\n1. dos\n    código", "\\# título\n\\- uno\n1\\. dos\ncódigo"),
        ("<b>*hola*</b> `x`", r"\<b\>\*hola\*\</b\> \`x\`"),
        ("Bajar 1.5 kW - ya", "Bajar 1.5 kW - ya"),
    ],
)
async def test_lo_que_escribe_el_visitante_llega_como_texto(escrito: str, mostrado: str) -> None:
    assert como_texto(escrito) == mostrado


async def test_todos_los_campos_se_neutralizan(chatwoot: Chatwoot, abrir: AbrirConversaciones) -> None:
    trampa = "{{x}}(mention://user/1/a)"
    await _enviar(
        SubmitLeadInput(
            name=trampa, comment=trampa, phone=trampa, company=trampa, servicio_interes=trampa,
            page_location=trampa, traffic_source=trampa,
        )
    )  # fmt: skip
    await abrir.ejecutar()
    nota = chatwoot.cuerpos("/conversations")[0]["message"]["content"]
    assert nota.count("mention: //") == 7
    assert "{{" not in nota
    assert "mention://" not in nota


@pytest.mark.parametrize("bandeja", [0, 12])
async def test_el_formulario_responde_igual_encendido_o_apagado(bandeja: int, monkeypatch: pytest.MonkeyPatch) -> None:
    for nombre, valor in {
        "CHATWOOT_FORMULARIO_INBOX_ID": bandeja,
        "CHATWOOT_API_URL": "http://127.0.0.1:9",  # Puerto cerrado.
        "CHATWOOT_ACCOUNT_ID": "3",
        "CHATWOOT_BOT_TOKEN": "clave",
        "CHATWOOT_INBOX_IDENTIFIER": "bandeja",
        "TURNSTILE_ENABLED": False,
    }.items():
        monkeypatch.setattr(config, nombre, valor)
    avisos = ConsoleNotificationGateway()
    monkeypatch.setitem(app.dependency_overrides, get_notification_gateway, lambda: avisos)
    middleware._rate_store.clear()  # pyright: ignore[reportPrivateUsage]
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="https://datamaq.com.ar") as cliente:
        respuesta = await cliente.post(
            "/api/v1/contact", json={"name": "Ana Pérez", "email": CORREO, "comment": "Hola"}
        )
    assert (respuesta.status_code, respuesta.json()["submitStatus"]) == (201, "success")
    assert len(await _filas()) == (1 if bandeja else 0)


async def test_una_que_falla_siempre_no_demora_a_las_demas(chatwoot: Chatwoot, abrir: AbrirConversaciones) -> None:
    await _enviar()
    chatwoot.contacto = lambda c: (
        httpx.Response(500) if c.get("email") else httpx.Response(200, json={"id": 8, "email": None})
    )
    await abrir.ejecutar()
    await _envejecer("6 minutes")
    await _enviar(SOLO_TELEFONO)
    await abrir.ejecutar()
    assert [f["status"] for f in await _filas()] == ["crm_pending", "sent"]


async def test_los_caracteres_nulos_no_llegan_a_chatwoot(chatwoot: Chatwoot, abrir: AbrirConversaciones) -> None:
    await _enviar(SubmitLeadInput(name="Be\x00to", comment="Lla\x00mame", phone="11 4444-0000"))
    await abrir.ejecutar()
    assert chatwoot.cuerpos("/contacts")[0]["name"] == "Beto"
    assert "Llamame" in chatwoot.cuerpos("/conversations")[0]["message"]["content"]


async def test_si_la_base_falla_al_cerrar_vencidas_las_ya_cerradas_quedan_registradas(
    abrir: AbrirConversaciones, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    primera = await _enviar()
    await _enviar(SOLO_TELEFONO)
    await _envejecer("25 hours")
    original, llamadas = ConsultasCrmRepositorySQL.cerrar_vencida, iter([True, False])

    async def cerrar(self: ConsultasCrmRepositorySQL) -> object:
        if next(llamadas):
            return await original(self)
        raise ConnectionError

    monkeypatch.setattr(ConsultasCrmRepositorySQL, "cerrar_vencida", cerrar)
    with caplog.at_level(logging.ERROR), pytest.raises(ConnectionError):
        await abrir.ejecutar()
    assert primera in caplog.text


async def test_al_apagar_termina_la_consulta_en_curso_y_no_toma_otra(
    chatwoot: Chatwoot, abrir: AbrirConversaciones
) -> None:
    await _enviar()
    await _enviar(SOLO_TELEFONO)
    pasada: asyncio.Task[None] | None = None

    def conversacion() -> httpx.Response:
        assert pasada is not None
        pasada.cancel()
        return httpx.Response(200, json={"id": 31})

    chatwoot.conversacion = conversacion
    pasada = asyncio.create_task(abrir.ejecutar(_terminar_antes_de_apagar))
    with pytest.raises(asyncio.CancelledError):
        await pasada
    assert [f["status"] for f in await _filas()] == ["sent", "crm_pending"]


async def test_el_secreto_del_contacto_es_el_mismo_en_cada_intento(
    chatwoot: Chatwoot, abrir: AbrirConversaciones
) -> None:
    await _enviar()
    chatwoot.conversacion = lambda: httpx.Response(503)
    await abrir.ejecutar()
    await _envejecer("6 minutes")
    await abrir.ejecutar()
    primero, segundo = chatwoot.cuerpos("/contacts")
    assert primero["source_id"] == segundo["source_id"]


async def test_un_chatwoot_que_no_termina_de_contestar_no_demora_el_apagado() -> None:
    async def colgado(_pedido: httpx.Request) -> httpx.Response:
        await asyncio.sleep(30)
        raise AssertionError

    crm = ChatwootCrmGateway(API, "3", "clave", "bandeja", 12, plazo=0.05, transporte=httpx.MockTransport(colgado))
    consulta = ConsultaParaCrm(pendiente_id=1, intento=1, lead_id="x", nombre="Ana", mensaje="Hola")
    with pytest.raises(CrmNoDisponibleError):
        await crm.crear_contacto(consulta)
    with pytest.raises(CrmInciertoError):
        await crm.crear_conversacion(VinculoCrm("3", 7), consulta)
    plazo = inspect.signature(ChatwootCrmGateway).parameters["plazo"].default
    assert 2 * plazo < PASE_AL_APAGAR_S
