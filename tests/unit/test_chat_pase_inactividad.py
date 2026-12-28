"""tests/unit/test_chat_pase_inactividad.py — Sin respuesta del visitante, la conversación pasa a una persona (#353)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio
import json
import logging
from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock

import httpx
import pytest
import pytest_asyncio
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import create_async_engine

from src.adapters.chat.controllers.webhook_controller import ChatwootWebhookController
from src.adapters.chat.gateways.aviso_por_correo import AvisoPorCorreo
from src.adapters.chat.gateways.bandeja_gateway import leer_mensaje
from src.adapters.chat.gateways.chatwoot_gateway import ChatwootGateway
from src.adapters.chat.gateways.responder_por_reglas import ResponderPorReglas
from src.adapters.leads.gateways.email_notification_gateway import EmailNotificationGateway
from src.application.chat.use_cases.atender_falla import AtenderFalla
from src.application.chat.use_cases.atender_mensaje import AtenderMensaje
from src.application.chat.use_cases.avisar_pase import AvisarPase
from src.application.chat.use_cases.esperar_respuesta import TOPE_PENDIENTES, EsperarRespuesta
from src.application.chat.use_cases.medir_contencion import medir_contencion
from src.application.chat.use_cases.pasar_por_inactividad import MARCA_DE_PASE, PLAZO_DE_TOMA, PasarPorInactividad
from src.domain.chat.entities import Espera
from src.domain.chat.ports import EsperasRepository
from src.domain.leads.value_objects import LeadSubmissionResult
from src.infrastructure.composicion import chat as composicion
from src.infrastructure.fastapi import app as modulo_app
from src.infrastructure.persistence.models.chat import ChatEsperaModel
from src.infrastructure.persistence.models.leads import Base
from src.infrastructure.persistence.repositories.esperas_repository import EsperasRepositorySQL
from src.infrastructure.settings.config import config

pytestmark = pytest.mark.asyncio

INICIO = datetime(2026, 12, 27, 10, 0, tzinfo=UTC)
MINUTOS = 10
BANDEJA = 4
CONVERSACION = 12


class Chatwoot:
    """Una conversación de Chatwoot v4.21.0 en memoria: lo que guarda, con los mismos nombres y tipos."""

    def __init__(self, reloj: list[datetime]) -> None:
        self.reloj = reloj
        self.estado = "pending"
        self.bandeja = BANDEJA
        self.atributos: dict[str, Any] = {}
        self.mensajes: list[dict[str, Any]] = []
        self.fallan: dict[str, int] = {}
        """Ruta y código con que contesta, hasta que la prueba lo quite."""
        self.al_anotar: Any = None

    def agregar(self, tipo: int, texto: str, *, privado: bool = False) -> None:
        cuando = int(self.reloj[0].timestamp())
        self.mensajes.append({"message_type": tipo, "content": texto, "private": privado, "created_at": cuando})

    @property
    def notas(self) -> list[str]:
        return [m["content"] for m in self.mensajes if m["private"]]

    async def atender(self, pedido: httpx.Request) -> httpx.Response:
        await asyncio.sleep(0)
        ruta = pedido.url.path.rsplit("/", 1)[-1]
        datos = json.loads(pedido.content or b"{}")
        clave = "nota" if datos.get("private") else ruta
        if clave in self.fallan:
            return httpx.Response(self.fallan[clave], json={"error": "x"})
        if pedido.method == "GET":
            return httpx.Response(200, json=self._ver())
        if ruta == "messages":
            self.agregar(1, datos["content"], privado=bool(datos.get("private")))
            if datos.get("private") and self.al_anotar:
                self.al_anotar()
        elif ruta == "custom_attributes":
            self.atributos.update(datos["custom_attributes"])
        elif ruta == "toggle_status":
            self.estado = datos["status"]
        return httpx.Response(200, json={})

    def _ver(self) -> dict[str, Any]:
        return {
            "id": CONVERSACION,
            "inbox_id": self.bandeja,
            "status": self.estado,
            "custom_attributes": self.atributos,
            "last_non_activity_message": self.mensajes[-1] if self.mensajes else None,
        }


class Correo(EmailNotificationGateway):
    def __init__(self) -> None:
        super().__init__("smtp.example.test", 587, "robot@example.test", "x", "equipo@example.test")
        self.enviados: list[tuple[str, str]] = []
        self.caido = False

    async def enviar_texto(self, asunto: str, cuerpo: str) -> None:
        if self.caido:
            raise OSError
        self.enviados.append((asunto, cuerpo))


class EsperasCaidas(EsperasRepository):
    """La base no responde."""

    async def anotar(self, conversacion_id: int, vence: datetime) -> None:
        raise OSError("clave de la base")

    async def tomar_vencida(self, ahora: datetime, plazo: timedelta) -> Espera | None:
        raise OSError

    async def postergar(self, espera: Espera, vence: datetime) -> None:
        raise OSError

    async def borrar(self, espera: Espera) -> None:
        raise OSError

    async def descartar_anteriores(self, limite: datetime) -> int:
        raise OSError


class Escena:
    """El robot completo sobre una base SQLite, con Chatwoot y el correo simulados."""

    def __init__(self, esperas: EsperasRepository) -> None:
        self.reloj = [INICIO]
        self.crm = Chatwoot(self.reloj)
        self.correo = Correo()
        self.esperas = esperas
        self.leads = AsyncMock()
        self.registros = ["success"]
        """Cómo termina cada registro; después, la clave ya está: repetido."""
        self.leads.execute.side_effect = self._registrar
        self._numero = 100
        self.pedidos: list[asyncio.Task[None]] = []
        self.pasarela = ChatwootGateway(
            "https://chat.example.test",
            "1",
            "token",
            logging.getLogger("prueba.chat"),
            esperar=AsyncMock(),
            transporte=httpx.MockTransport(self.crm.atender),
        )
        self.robot, self.pase = self.proceso()

    async def _registrar(self, _: object) -> LeadSubmissionResult:
        return LeadSubmissionResult(self.registros.pop(0) if self.registros else "duplicate", "lead_1")

    def ahora(self) -> datetime:
        return self.reloj[0]

    def proceso(self) -> tuple[ChatwootWebhookController, PasarPorInactividad]:
        """Un proceso del servidor: la memoria es propia; la base y Chatwoot, compartidos."""
        avisos = AvisoPorCorreo(self.correo, esperar=AsyncMock())
        esperar = EsperarRespuesta(self.esperas, self.ahora, MINUTOS)
        atender = AtenderMensaje(
            ResponderPorReglas(),
            self.pasarela,
            self.leads,
            self.ahora,
            esperar,
            lambda numero, datos: self.pedidos.append(
                asyncio.create_task(AvisarPase(avisos).sin_contacto(numero, datos))
            ),
            lambda numero: self.pedidos.append(asyncio.create_task(AvisarPase(avisos).reapertura(numero))),
            lambda numero, datos: self.pedidos.append(asyncio.create_task(AvisarPase(avisos).completa(numero, datos))),
            cuenta="1",
        )
        falla = AtenderFalla(self.pasarela, avisos, self.ahora)
        robot = ChatwootWebhookController("x", atender, falla, logging.getLogger("prueba.chat"), self.ahora, esperar)
        pase = PasarPorInactividad(
            self.pasarela,
            self.esperas,
            AvisarPase(avisos),
            self.ahora,
            minutos=MINUTOS,
            bandeja_id=BANDEJA,
        )
        return robot, pase

    async def escribe(self, texto: str) -> str:
        self._numero += 1
        if self.crm.estado == "resolved":
            self.crm.estado = "pending"
        self.crm.agregar(0, texto)
        cuerpo: dict[str, Any] = {
            "event": "message_created",
            "id": self._numero,
            "message_type": "incoming",
            "content": texto,
            "sender": {"id": 3, "type": "contact"},
            "conversation": {
                "id": CONVERSACION,
                "status": self.crm.estado,
                "updated_at": self.ahora().timestamp(),
                "custom_attributes": dict(self.crm.atributos),
            },
        }
        return await self.robot.procesar(json.dumps(cuerpo).encode())

    async def pasan(self, minutos: float) -> None:
        self.reloj[0] += timedelta(minutes=minutos)
        await self.robot.pasar_inactivas(self.pase)

    async def anotadas(self) -> int:
        """Las que quedan, sin importar cuándo venzan: cuenta y descarta."""
        return await self.esperas.descartar_anteriores(INICIO + timedelta(days=3650))


@pytest_asyncio.fixture
async def escena(tmp_path: Any) -> AsyncGenerator[Escena]:
    motor = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'esperas.db'}")
    async with motor.begin() as conexion:
        await conexion.run_sync(Base.metadata.tables[ChatEsperaModel.__tablename__].create)
    yield Escena(EsperasRepositorySQL(motor))
    await motor.dispose()


async def test_a_los_diez_minutos_pasa_con_una_nota_y_un_solo_correo(
    escena: Escena, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    await escena.escribe("Hola, no enfría la cámara de Ana Pérez")
    await escena.pasan(9.9)
    assert (escena.crm.estado, escena.correo.enviados) == ("pending", [])

    await escena.pasan(0.2)
    assert escena.crm.estado == "open"
    [nota] = escena.crm.notas
    assert "un teléfono o email" in nota
    assert "no enfría la cámara de Ana Pérez" in nota
    assert escena.correo.enviados == [
        (
            "[Chat] Conversación 12: quedó a medias, contestá vos",
            "El visitante no contestó en 10 minutos. La conversación 12 quedó abierta en la bandeja.\n\n"
            "Lo que dejó el visitante:\n- Consulta: Hola, no enfría la cámara de Ana Pérez",
        )
    ]
    assert "Ana" not in caplog.text
    assert medir_contencion(caplog.text.splitlines()).derivadas == 1
    await escena.pasan(60)
    assert len(escena.correo.enviados) == len(escena.crm.notas) == 1
    assert await escena.anotadas() == 0


async def test_cada_respuesta_empieza_a_contar_de_nuevo(escena: Escena) -> None:
    await escena.escribe("hola")
    escena.reloj[0] += timedelta(minutes=9)
    await escena.escribe("11 5555 1234")
    await escena.pasan(9)
    assert escena.crm.estado == "pending"
    await escena.pasan(1)
    assert escena.crm.estado == "open"
    assert "- Contacto: 11 5555 1234" in escena.crm.notas[0]


async def test_si_termino_el_recorrido_no_queda_nada_por_pasar(escena: Escena) -> None:
    await escena.escribe("hola")
    await escena.escribe("quiero una persona")
    await escena.pasan(30)
    assert escena.crm.notas == []
    assert await escena.anotadas() == 0


@pytest.mark.parametrize("estado", ["open", "resolved", "snoozed"])
async def test_si_ya_la_atiende_una_persona_no_hace_nada(escena: Escena, estado: str) -> None:
    await escena.escribe("hola")
    escena.crm.estado = estado
    await escena.pasan(11)
    assert (escena.crm.estado, escena.crm.notas, escena.correo.enviados) == (estado, [], [])
    assert await escena.anotadas() == 0


async def test_si_hubo_un_mensaje_que_el_robot_no_vio_espera_desde_ese_mensaje(escena: Escena) -> None:
    await escena.escribe("hola")
    escena.reloj[0] += timedelta(minutes=8)
    escena.crm.agregar(0, "¿siguen ahí?")
    await escena.pasan(3)
    assert escena.crm.estado == "pending"
    await escena.pasan(8)
    assert escena.crm.estado == "open"


@pytest.mark.parametrize("cambio", ["la_toma_una_persona", "contesta_el_visitante"])
async def test_se_mira_de_nuevo_justo_antes_de_abrirla(escena: Escena, cambio: str) -> None:
    await escena.escribe("hola")

    def cambiar() -> None:
        if cambio == "la_toma_una_persona":
            escena.crm.estado = "resolved"
        else:
            escena.crm.agregar(0, "acá estoy")

    escena.crm.al_anotar = cambiar
    await escena.pasan(11)
    assert escena.crm.estado != "open"
    assert escena.correo.enviados == []


async def test_si_contesta_justo_cuando_empieza_el_pase_lo_atiende_el_robot(escena: Escena) -> None:
    await escena.escribe("hola")
    escena.reloj[0] += timedelta(minutes=11)
    pase = asyncio.create_task(escena.robot.pasar_inactivas(escena.pase))
    while not escena.crm.notas:  # noqa: ASYNC110 — cede el turno hasta que el pase esté en curso.
        await asyncio.sleep(0)
    datos: dict[str, Any] = {"id": CONVERSACION, "status": "pending", "custom_attributes": dict(escena.crm.atributos)}
    aviso: dict[str, Any] = {
        "event": "message_created",
        "id": 900,
        "message_type": "incoming",
        "content": "11 5555 1234",
        "sender": {"id": 3, "type": "contact"},
        "conversation": datos,
    }
    resultado = await escena.robot.procesar(json.dumps(aviso).encode())
    await pase
    assert resultado == "respondido"
    assert (escena.crm.estado, escena.correo.enviados) == ("pending", [])
    assert escena.crm.atributos["bot_contacto"] == "11 5555 1234"
    await escena.pasan(11)
    assert (escena.crm.estado, len(escena.correo.enviados)) == ("open", 1)


async def test_dos_procesos_no_la_pasan_dos_veces(escena: Escena) -> None:
    await escena.escribe("hola")
    otro_robot, otro_pase = escena.proceso()
    escena.reloj[0] += timedelta(minutes=11)
    await asyncio.gather(escena.robot.pasar_inactivas(escena.pase), otro_robot.pasar_inactivas(otro_pase))
    assert len(escena.correo.enviados) == len(escena.crm.notas) == 1


@pytest.mark.parametrize("ruta", ["nota", "custom_attributes"])
async def test_sin_la_nota_o_la_marca_pasa_igual(escena: Escena, ruta: str) -> None:
    await escena.escribe("hola")
    escena.crm.fallan = {ruta: 422}
    await escena.pasan(11)
    assert escena.crm.estado == "open"
    assert len(escena.correo.enviados) == 1


async def test_si_no_se_pudo_abrir_se_retoma_sin_repetir_la_nota(escena: Escena) -> None:
    await escena.escribe("hola")
    escena.crm.fallan = {"toggle_status": 500}
    await escena.pasan(11)
    assert (escena.crm.estado, escena.correo.enviados) == ("pending", [])
    escena.crm.fallan = {}
    await escena.pasan(1)
    assert escena.crm.estado == "pending", "sigue tomada: podría ser otro proceso"
    await escena.pasan(PLAZO_DE_TOMA.total_seconds() / 60)
    assert escena.crm.estado == "open"
    assert len(escena.correo.enviados) == len(escena.crm.notas) == 1


async def test_si_se_corto_despues_de_abrirla_sale_el_correo_que_faltaba(escena: Escena) -> None:
    await escena.escribe("hola")
    escena.crm.atributos[MARCA_DE_PASE] = escena.crm.atributos["bot_ultimo_mensaje"]
    escena.crm.estado = "open"
    await escena.pasan(11)
    await escena.pasan(11)
    assert len(escena.correo.enviados) == 1
    assert escena.crm.notas == []


async def test_si_falla_la_base_al_final_no_repite_el_correo_y_el_robot_se_calla(
    escena: Escena, monkeypatch: pytest.MonkeyPatch
) -> None:
    await escena.escribe("hola")
    with monkeypatch.context() as parche:
        parche.setattr(escena.esperas, "borrar", AsyncMock(side_effect=OSError))
        await escena.pasan(11)
    assert (escena.crm.estado, len(escena.correo.enviados)) == ("open", 1)
    # Un aviso atrasado, todavía con el estado viejo.
    escena.crm.estado = "pending"
    assert await escena.escribe("¿hola?") == "ignorado:conversacion_derivada"
    escena.crm.estado = "open"
    await escena.pasan(6)
    assert len(escena.correo.enviados) == 1
    assert await escena.anotadas() == 0


async def test_sin_correo_pasa_igual_y_queda_en_el_registro(escena: Escena, caplog: pytest.LogCaptureFixture) -> None:
    await escena.escribe("hola")
    escena.correo.caido = True
    await escena.pasan(11)
    assert escena.crm.estado == "open"
    assert "NADIE FUE AVISADO de la conversación 12" in caplog.text


async def test_si_una_persona_la_devuelve_y_vuelve_a_quedar_a_medias_pasa_otra_vez(escena: Escena) -> None:
    await escena.escribe("hola")
    await escena.pasan(11)
    escena.reloj[0] += timedelta(minutes=5)
    escena.crm.estado = "pending"
    await escena.pasan(60)
    assert escena.crm.estado == "pending", "nadie escribió después de devolverla"
    await escena.escribe("11 5555 1234")
    await escena.pasan(11)
    assert escena.crm.estado == "open"
    assert len(escena.correo.enviados) == 2


async def test_lo_vencido_hace_mas_de_un_dia_se_descarta_sin_pasar(
    escena: Escena, caplog: pytest.LogCaptureFixture
) -> None:
    await escena.escribe("hola")
    await escena.pasan(60 * 24 + 11)
    assert escena.crm.estado == "pending"
    assert "más de 24 horas descartadas" in caplog.text
    assert await escena.anotadas() == 0


async def test_otra_bandeja_no_se_toca_y_queda_en_el_registro(escena: Escena, caplog: pytest.LogCaptureFixture) -> None:
    await escena.escribe("hola")
    escena.crm.bandeja = 9
    await escena.pasan(11)
    assert (escena.crm.estado, escena.crm.notas) == ("pending", [])
    assert "CHATWOOT_INBOX_ID" in caplog.text


async def test_una_conversacion_borrada_en_chatwoot_deja_de_seguirse(escena: Escena) -> None:
    await escena.escribe("hola")
    escena.crm.fallan = {str(CONVERSACION): 404}
    await escena.pasan(11)
    assert await escena.anotadas() == 0


async def test_con_la_base_caida_el_robot_contesta_igual(escena: Escena, caplog: pytest.LogCaptureFixture) -> None:
    escena.esperas = EsperasCaidas()
    escena.robot, _ = escena.proceso()
    assert await escena.escribe("hola") == "saludado"
    assert escena.crm.mensajes[-1]["message_type"] == 1
    assert "La espera de la conversación 12 no se anotó, se reintenta: OSError" in caplog.text
    assert "clave de la base" not in caplog.text


async def test_la_espera_que_no_se_pudo_anotar_se_recupera_con_su_vencimiento(
    escena: Escena, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    with monkeypatch.context() as parche:
        parche.setattr(escena.esperas, "anotar", AsyncMock(side_effect=OSError))
        await escena.escribe("hola")
    await escena.pasan(5)
    assert "Espera recuperada: conversacion=12" in caplog.text
    await escena.pasan(4.9)
    assert escena.crm.estado == "pending"
    await escena.pasan(0.2)
    assert (escena.crm.estado, len(escena.correo.enviados)) == ("open", 1)


async def test_la_espera_atrasada_no_pisa_una_mas_nueva(escena: Escena, monkeypatch: pytest.MonkeyPatch) -> None:
    with monkeypatch.context() as parche:
        parche.setattr(escena.esperas, "anotar", AsyncMock(side_effect=OSError))
        await escena.escribe("hola")
    escena.reloj[0] += timedelta(minutes=8)
    await escena.escribe("11 5555 1234")
    anotar = AsyncMock(wraps=escena.esperas.anotar)
    monkeypatch.setattr(escena.esperas, "anotar", anotar)
    await escena.pasan(9)
    assert escena.crm.estado == "pending"
    anotar.assert_not_awaited()


async def test_una_espera_atrasada_de_una_conversacion_ya_derivada_no_la_pasa(
    escena: Escena, monkeypatch: pytest.MonkeyPatch
) -> None:
    with monkeypatch.context() as parche:
        parche.setattr(escena.esperas, "anotar", AsyncMock(side_effect=OSError))
        await escena.escribe("hola")
    await escena.escribe("quiero una persona")
    await asyncio.gather(*escena.pedidos)
    escena.correo.enviados.clear()
    await escena.pasan(11)
    assert (escena.crm.notas, escena.correo.enviados) == ([], [])
    assert await escena.anotadas() == 0


async def test_con_la_base_caida_se_corta_en_la_primera_y_la_memoria_tiene_tope(
    escena: Escena, caplog: pytest.LogCaptureFixture
) -> None:
    caidas = EsperasCaidas()
    esperar = EsperarRespuesta(caidas, escena.ahora, MINUTOS)
    for numero in range(TOPE_PENDIENTES + 1):
        await esperar.ejecutar(numero)
    await esperar.ejecutar(0)
    assert len(esperar.pendientes) == TOPE_PENDIENTES
    assert f"La conversación {TOPE_PENDIENTES} queda sin seguimiento" in caplog.text

    caidas.anotar = AsyncMock(side_effect=OSError)
    robot = ChatwootWebhookController("x", AsyncMock(), AsyncMock(), logging.getLogger("prueba.chat"), esperar=esperar)
    with pytest.raises(OSError):
        await robot.pasar_inactivas(
            PasarPorInactividad(escena.pasarela, caidas, AsyncMock(), escena.ahora, minutos=MINUTOS, bandeja_id=BANDEJA)
        )
    assert caidas.anotar.await_count == 1


async def test_el_panel_no_muestra_una_nota_privada() -> None:
    """Chatwoot las filtra (`filter_internal_messages`); el panel tampoco las muestra si un día las manda."""
    nota: dict[str, Any] = {"id": 1, "message_type": 1, "content": "Quedó a medias", "created_at": 1}
    assert leer_mensaje(nota) is not None
    assert leer_mensaje({**nota, "private": True}) is None


# --- Pide una persona ---


async def test_si_pide_una_persona_sin_dejar_contacto_sale_un_correo(escena: Escena) -> None:
    await escena.escribe("hola")
    assert await escena.escribe("quiero una persona") == "derivado"
    await asyncio.gather(*escena.pedidos)
    assert escena.crm.estado == "open"
    assert escena.correo.enviados == [
        (
            "[Chat] Conversación 12: sin contacto, contestá vos",
            "El visitante no dejó contacto. La conversación 12 quedó abierta en la bandeja.",
        )
    ]


async def test_a_la_segunda_que_no_se_entiende_el_contacto_pasa_y_avisa(escena: Escena) -> None:
    await escena.escribe("hola")
    assert await escena.escribe("después te paso") == "saludado"
    assert await escena.escribe("5555 123") == "derivado"
    await asyncio.gather(*escena.pedidos)
    assert escena.crm.estado == "open"
    assert [asunto for asunto, _ in escena.correo.enviados] == ["[Chat] Conversación 12: sin contacto, contestá vos"]


RECORRIDO = ("hola", "11 5555 1234", "Banco de capacitores", "Pilar", "Ana Inventada", "Planta Inventada")


async def test_al_terminar_sale_un_solo_correo_con_todos_los_datos(
    escena: Escena, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)
    for texto in RECORRIDO:
        await escena.escribe(texto)
    assert escena.pedidos == [], "todavía falta contestar"
    assert await escena.escribe("Nos cobran reactiva") == "derivado"
    # Chatwoot repite el último aviso, todavía con el estado viejo.
    escena.crm.estado = "pending"
    escena._numero -= 1
    assert (await escena.escribe("Nos cobran reactiva")).startswith("ignorado")
    escena.robot, escena.pase = escena.proceso()
    escena.crm.estado = "pending"
    escena._numero -= 1
    assert await escena.escribe("Nos cobran reactiva") == "duplicado", "tampoco después de un reinicio"
    escena.crm.estado = "open"
    await escena.pasan(30)
    await asyncio.gather(*escena.pedidos)
    assert escena.correo.enviados == [
        (
            "[Chat] Conversación 12: consulta completa, contestá vos",
            "El robot terminó. La conversación 12 quedó abierta en la bandeja.\n\nLo que dejó el visitante:\n"
            "- Consulta: Nos cobran reactiva\n- Contacto: 11 5555 1234\n- Servicio: Banco de capacitores\n"
            "- Localidad: Pilar\n- Nombre: Ana Inventada\n- Empresa: Planta Inventada",
        )
    ]
    assert not [dato for dato in ("Inventada", "5555", "reactiva") if dato in caplog.text]


async def test_si_pide_una_persona_con_contacto_sale_uno_con_lo_que_dejo(escena: Escena) -> None:
    for texto in (*RECORRIDO[:4], "quiero una persona"):
        await escena.escribe(texto)
    await asyncio.gather(*escena.pedidos)
    [(asunto, cuerpo)] = escena.correo.enviados
    assert "consulta completa" in asunto
    assert "- Localidad: Pilar" in cuerpo


async def test_si_deja_el_contacto_y_pide_una_persona_junto_alcanza_el_aviso_de_consulta(escena: Escena) -> None:
    await escena.escribe("hola")
    assert await escena.escribe("ana@example.com, quiero hablar con una persona") == "derivado"
    assert escena.pedidos == []


@pytest.mark.parametrize("estado", ["retry_required", "duplicate"], ids=["base_caida", "tomada_por_repetida"])
async def test_si_ese_registro_no_quedo_como_nuevo_sale_el_correo_con_los_datos(escena: Escena, estado: str) -> None:
    escena.registros = [estado]
    await escena.escribe("hola")
    assert await escena.escribe("ana@example.com, quiero hablar con una persona") == "derivado"
    await asyncio.gather(*escena.pedidos)
    [(asunto, cuerpo)] = escena.correo.enviados
    assert "consulta completa" in asunto
    assert "- Contacto: ana@example.com" in cuerpo


async def test_si_recien_se_registra_al_terminar_alcanza_el_aviso_de_consulta(escena: Escena) -> None:
    """La base falló al dejar el contacto y volvió: el aviso de consulta nueva sale al final, con todo."""
    escena.registros = ["retry_required", "success"]
    for texto in (*RECORRIDO, "Nos cobran reactiva"):
        await escena.escribe(texto)
    assert (escena.crm.estado, escena.pedidos) == ("open", [])


async def test_si_abandona_los_datos_van_en_el_correo_de_a_medias(escena: Escena) -> None:
    for texto in RECORRIDO[:4]:
        await escena.escribe(texto)
    await escena.pasan(11)
    [(asunto, cuerpo)] = escena.correo.enviados
    assert "quedó a medias" in asunto
    assert "- Servicio: Banco de capacitores\n- Localidad: Pilar" in cuerpo
    assert escena.pedidos == []


async def test_sin_contacto_el_correo_lleva_lo_que_conto(escena: Escena) -> None:
    for texto in ("Hola, no enfría la cámara", "quiero una persona"):
        await escena.escribe(texto)
    await asyncio.gather(*escena.pedidos)
    [(asunto, cuerpo)] = escena.correo.enviados
    assert "sin contacto" in asunto
    assert cuerpo.endswith("Lo que dejó el visitante:\n- Consulta: Hola, no enfría la cámara")


@pytest.mark.parametrize("contacto", ["11 5555 1234", ""])
async def test_si_vuelve_a_escribir_despues_del_cierre_sale_un_correo_por_reapertura(
    escena: Escena, contacto: str
) -> None:
    for texto in filter(None, ("hola", contacto, "quiero una persona")):
        await escena.escribe(texto)
    await asyncio.gather(*escena.pedidos)
    escena.correo.enviados.clear()
    reapertura = (
        "[Chat] Conversación 12: volvió a escribir, contestá vos",
        "El visitante volvió a escribir en una conversación terminada. La conversación 12 quedó abierta en la bandeja.",
    )
    for veces in (1, 2):
        escena.crm.estado = "resolved"
        escena.reloj[0] += timedelta(days=1)
        assert await escena.escribe("Sigue sin enfriar") == "derivado"
        assert (await escena.escribe("¿Me leen?")).startswith("ignorado"), "ya está abierta"
        await asyncio.gather(*escena.pedidos)
        assert escena.correo.enviados == [reapertura] * veces


@pytest.mark.parametrize("contacto", ["11 5555 1234", ""])
async def test_si_ese_correo_falla_la_conversacion_pasa_igual(
    escena: Escena, caplog: pytest.LogCaptureFixture, contacto: str
) -> None:
    escena.correo.caido = True
    for texto in filter(None, ("hola", contacto)):
        await escena.escribe(texto)
    assert await escena.escribe("quiero una persona") == "derivado"
    await asyncio.gather(*escena.pedidos)
    assert escena.crm.estado == "open"
    assert "NADIE FUE AVISADO de la conversación 12" in caplog.text


# --- Encendido ---


def _encender(monkeypatch: pytest.MonkeyPatch, **cambios: Any) -> None:
    valores: dict[str, Any] = {
        "ES_WHATSAPP": False,
        "CHAT_BOT_HABILITADO": True,
        "CHAT_PASE_INACTIVIDAD_MIN": 10,
        "CHATWOOT_INBOX_ID": 4,
        "CHATWOOT_API_URL": "https://chat.example.test",
    }
    for nombre, valor in (valores | cambios).items():
        monkeypatch.setattr(config, nombre, valor)
    composicion.obtener_controlador_chat.cache_clear()


async def test_encendido_arma_el_pase(monkeypatch: pytest.MonkeyPatch) -> None:
    _encender(monkeypatch)
    try:
        assert composicion.crear_pase_por_inactividad() is not None
    finally:
        composicion.obtener_controlador_chat.cache_clear()


@pytest.mark.parametrize(
    "cambio",
    [
        {"ES_WHATSAPP": True},
        {"CHAT_BOT_HABILITADO": False},
        {"CHAT_PASE_INACTIVIDAD_MIN": 0},
        {"CHATWOOT_INBOX_ID": 0},
    ],
)
async def test_apagado_no_arranca_ni_anota_esperas(monkeypatch: pytest.MonkeyPatch, cambio: dict[str, Any]) -> None:
    _encender(monkeypatch, **cambio)
    assert composicion.crear_pase_por_inactividad() is None
    assert composicion._crear_esperar() is None  # pyright: ignore[reportPrivateUsage]
    await asyncio.wait_for(modulo_app._pase_loop_chat(), timeout=1)  # pyright: ignore[reportPrivateUsage]


async def test_al_apagar_termina_el_pase_en_curso(monkeypatch: pytest.MonkeyPatch) -> None:
    pasos: list[str] = []

    async def pasar() -> None:
        pasos.append("correo")
        await asyncio.sleep(0.05)
        pasos.append("borrada")

    monkeypatch.setattr(modulo_app, "PASE_CADA_S", 0)
    monkeypatch.setattr(modulo_app, "crear_pase_por_inactividad", lambda: pasar)
    async with modulo_app.lifespan(FastAPI()):
        while not pasos:  # noqa: ASYNC110
            await asyncio.sleep(0)
    assert pasos[-1] == "borrada"
    assert not [t for t in asyncio.all_tasks() if t.get_name() == "chat_pase_loop"]


async def test_una_pasada_que_falla_no_corta_el_ciclo(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    pasar = AsyncMock(side_effect=[OSError("clave"), None, None])
    monkeypatch.setattr(modulo_app, "PASE_CADA_S", 0)
    monkeypatch.setattr(modulo_app, "crear_pase_por_inactividad", lambda: pasar)
    tarea = asyncio.create_task(modulo_app._pase_loop_chat())  # pyright: ignore[reportPrivateUsage]
    while pasar.await_count < 2:  # noqa: ASYNC110
        await asyncio.sleep(0)
    tarea.cancel()
    await asyncio.gather(tarea, return_exceptions=True)
    assert "Falló una pasada del pase por inactividad: OSError" in caplog.text
    assert "clave" not in caplog.text
