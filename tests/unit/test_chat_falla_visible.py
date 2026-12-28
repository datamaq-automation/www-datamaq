"""tests/unit/test_chat_falla_visible.py — Si el robot falla, una persona se entera."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio
import json
import logging
import smtplib
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from typing import Any
from unittest.mock import AsyncMock

import httpx
import pytest

from src.adapters.chat.controllers.webhook_controller import ChatwootWebhookController
from src.adapters.chat.gateways.aviso_por_correo import AvisoPorCorreo
from src.adapters.chat.gateways.chatwoot_gateway import ChatwootGateway
from src.adapters.chat.gateways.comprobacion import ComprobacionChatwoot
from src.adapters.chat.gateways.responder_por_reglas import ResponderPorReglas
from src.adapters.leads.gateways.email_notification_gateway import EmailNotificationGateway
from src.application.chat.use_cases.atender_falla import ENTRE_AVISOS, AtenderFalla
from src.application.chat.use_cases.atender_mensaje import AtenderMensaje
from src.application.chat.use_cases.medir_contencion import medir_contencion
from src.domain.chat.entities import MensajeBot
from src.domain.chat.ports import AvisosGateway
from src.infrastructure.composicion import chat as composicion
from src.infrastructure.settings.config import config

pytestmark = pytest.mark.asyncio

URL = "https://chat.example.test"
AHORA = datetime(2026, 12, 23, 10, 0, tzinfo=UTC)
Paso = int | Exception


class Servidor:
    """Contesta con `pasos`, uno por pedido, y después siempre 200."""

    def __init__(self, *pasos: Paso) -> None:
        self.pasos = list(pasos)
        self.pedidos: list[httpx.Request] = []
        self.pausas: list[float] = []

    async def _atender(self, pedido: httpx.Request) -> httpx.Response:
        self.pedidos.append(pedido)
        await asyncio.sleep(0)  # Como en la red: mientras contesta, entran otros mensajes.
        paso = self.pasos.pop(0) if self.pasos else 200
        if isinstance(paso, Exception):
            raise paso
        return httpx.Response(paso, json={})

    async def esperar(self, segundos: float) -> None:
        self.pausas.append(segundos)

    def pasarela(self) -> ChatwootGateway:
        return ChatwootGateway(
            URL,
            "1",
            "token-de-prueba",
            logging.getLogger("prueba.chat"),
            esperar=self.esperar,
            transporte=httpx.MockTransport(self._atender),
        )

    def rutas(self) -> list[str]:
        return [pedido.url.path.rsplit("/", 1)[-1] for pedido in self.pedidos]


class Correo(EmailNotificationGateway):
    """SMTP en memoria. `fallas` son los primeros envíos que fallan."""

    def __init__(self, fallas: int = 0) -> None:
        super().__init__("smtp.example.test", 587, "robot@example.test", "x", "equipo@example.test")
        self.fallas = fallas
        self.enviados: list[EmailMessage] = []

    def _send_email(self, msg: EmailMessage) -> None:
        if self.fallas:
            self.fallas -= 1
            raise smtplib.SMTPServerDisconnected
        self.enviados.append(msg)


class AvisosEnMemoria(AvisosGateway):
    def __init__(self) -> None:
        self.avisadas: list[int] = []

    async def avisar_falla(self, conversacion_id: int, error: str, *, abierta: bool) -> None:
        self.avisadas.append(conversacion_id)

    async def avisar_inactividad(self, conversacion_id: int, minutos: int, datos: str) -> None:
        raise AssertionError("no es una falla")

    async def avisar_completa(self, conversacion_id: int, datos: str) -> None:
        raise AssertionError("no es una falla")

    async def avisar_sin_contacto(self, conversacion_id: int, datos: str) -> None:
        raise AssertionError("no es una falla")

    async def avisar_reapertura(self, conversacion_id: int) -> None:
        raise AssertionError("no es una falla")


async def _sin_espera(_: float) -> None:
    return None


def _robot(servidor: Servidor, correo: Correo | None) -> ChatwootWebhookController:
    pasarela, leads = servidor.pasarela(), AsyncMock()
    atender = AtenderMensaje(ResponderPorReglas(), pasarela, leads, lambda: AHORA, cuenta="1")
    falla = AtenderFalla(pasarela, AvisoPorCorreo(correo, esperar=_sin_espera), lambda: AHORA)
    return ChatwootWebhookController("secreto", atender, falla, logging.getLogger("prueba.chat"), lambda: AHORA)


def _mensaje(
    texto: Any = "Soy Ana Pérez, 11 5555 1234",
    *,
    numero: int = 55,
    estado: str = "pending",
    privado: bool = False,
    modificada: Any = None,
) -> bytes:
    return json.dumps(
        {
            "event": "message_created",
            "id": numero,
            "message_type": "incoming",
            "content": texto,
            "content_type": "text",
            "private": privado,
            "sender": {"id": 3, "type": "contact"},
            "conversation": {"id": 12, "status": estado, "updated_at": modificada, "custom_attributes": {}},
        }
    ).encode()


@pytest.mark.parametrize("falla", [429, 503, httpx.ConnectError("x"), httpx.ConnectTimeout("x")])
async def test_un_mensaje_se_reintenta_si_chatwoot_no_lo_proceso(falla: Paso) -> None:
    servidor = Servidor(falla)
    await servidor.pasarela().enviar(12, MensajeBot("hola"))
    assert servidor.rutas() == ["messages", "messages"]


@pytest.mark.parametrize("falla", [500, 502, 504, httpx.ReadTimeout("x"), httpx.RemoteProtocolError("x")])
async def test_un_mensaje_que_pudo_llegar_no_se_repite(falla: Paso) -> None:
    servidor = Servidor(falla)
    with pytest.raises(httpx.HTTPError):
        await servidor.pasarela().enviar(12, MensajeBot("hola"))
    assert servidor.rutas() == ["messages"]


@pytest.mark.parametrize("falla", [500, httpx.ReadTimeout("x")])
async def test_guardar_datos_se_reintenta_porque_repetirlo_no_duplica(falla: Paso) -> None:
    servidor = Servidor(falla, falla)
    await servidor.pasarela().guardar_atributos(12, {"a": 1})
    assert len(servidor.pedidos) == 3
    assert servidor.pausas == [1.0, 4.0]


async def test_los_reintentos_tienen_tope() -> None:
    servidor = Servidor(*[503] * 9)
    with pytest.raises(httpx.HTTPStatusError):
        await servidor.pasarela().guardar_atributos(12, {})
    assert len(servidor.pedidos) == 3


async def test_un_token_rechazado_no_se_reintenta() -> None:
    servidor = Servidor(401)
    with pytest.raises(httpx.HTTPStatusError):
        await servidor.pasarela().guardar_atributos(12, {})
    assert len(servidor.pedidos) == 1


async def test_una_falla_transitoria_no_molesta_a_nadie() -> None:
    servidor, correo = Servidor(503), Correo()
    assert await _robot(servidor, correo).procesar(_mensaje()) == "saludado"
    assert not correo.enviados
    assert "toggle_status" not in servidor.rutas()


async def test_con_el_token_rechazado_avisa_por_correo_sin_datos_del_visitante() -> None:
    servidor, correo = Servidor(401, 401), Correo()
    assert await _robot(servidor, correo).procesar(_mensaje()) == "error"
    [aviso] = correo.enviados
    texto = f"{aviso['Subject']}\n{aviso.get_content()}"
    assert "12" in aviso["Subject"]
    assert "HTTP 401" in texto
    assert "CHATWOOT_BOT_TOKEN" in texto
    assert "Sigue como pendiente" in texto
    assert not any(dato in texto for dato in ("Ana", "5555", "token-de-prueba"))


async def test_con_la_cuenta_equivocada_el_primer_mensaje_avisa(caplog: pytest.LogCaptureFixture) -> None:
    servidor, correo = Servidor(404, 404), Correo()
    assert await _robot(servidor, correo).procesar(_mensaje()) == "error"
    [aviso] = correo.enviados
    assert "CHATWOOT_ACCOUNT_ID" in aviso.get_content()
    assert "Sigue como pendiente" in aviso.get_content()
    assert "Fallo atendiendo conversación 12: HTTP 404" in caplog.text


async def test_si_el_token_sirve_la_conversacion_queda_abierta() -> None:
    # Se guardan los datos y falla el envío del mensaje.
    servidor, correo = Servidor(200, 500), Correo()
    assert await _robot(servidor, correo).procesar(_mensaje()) == "error"
    assert servidor.rutas() == ["custom_attributes", "messages", "toggle_status"]
    assert json.loads(servidor.pedidos[-1].content) == {"status": "open"}
    assert "Quedó abierta" in correo.enviados[0].get_content()


async def test_un_mensaje_que_no_se_puede_leer_tambien_avisa() -> None:
    servidor, correo = Servidor(), Correo()
    assert await _robot(servidor, correo).procesar(_mensaje({"raro": 1})) == "payload_invalido"
    assert servidor.rutas() == ["toggle_status"]
    assert "mensaje ilegible" in correo.enviados[0].get_content()


@pytest.mark.parametrize(("estado", "privado"), [("open", False), ("snoozed", False), ("pending", True)])
async def test_un_mensaje_ilegible_que_no_es_del_robot_no_avisa(estado: str, privado: bool) -> None:
    servidor, correo = Servidor(), Correo()
    cuerpo = _mensaje({"raro": 1}, estado=estado, privado=privado)
    assert await _robot(servidor, correo).procesar(cuerpo) == "payload_invalido"
    assert not servidor.pedidos
    assert not correo.enviados


async def test_si_la_paso_a_una_persona_el_robot_no_contesta_lo_que_esperaba() -> None:
    servidor, correo = Servidor(200, 500), Correo()
    robot = _robot(servidor, correo)
    resultados = await asyncio.gather(robot.procesar(_mensaje()), robot.procesar(_mensaje("Hola", numero=56)))
    assert resultados == ["error", "ignorado:conversacion_derivada"]
    assert servidor.rutas() == ["custom_attributes", "messages", "toggle_status"]
    # Si la persona la devuelve al robot, vuelve a contestar.
    assert not (await robot.procesar(_mensaje("Hola", numero=57))).startswith("ignorado")


@pytest.mark.parametrize("evento", ["message_created", "message_updated"])
async def test_un_aviso_atrasado_no_se_contesta_y_lo_que_llega_despues_si(evento: str) -> None:
    robot = _robot(Servidor(200, 500), Correo())
    assert await robot.procesar(_mensaje()) == "error"
    antes, despues = AHORA.timestamp() - 1, AHORA.timestamp() + 1

    def _aviso(numero: int, modificada: float) -> bytes:
        datos = json.loads(_mensaje("Hola", numero=numero, modificada=modificada))
        opcion = {"submitted_values": [{"title": "Otro tema", "value": "otro"}]}
        return json.dumps(
            datos | {"event": evento, "content_type": "input_select", "content_attributes": opcion}
        ).encode()

    # Llega con el estado viejo cuando ya nadie espera turno.
    assert await robot.procesar(_aviso(56, antes)) == "ignorado:conversacion_derivada"
    # Una persona se la devolvió al robot.
    assert not (await robot.procesar(_aviso(57, despues))).startswith("ignorado")


async def test_si_la_devuelven_mientras_sale_el_correo_el_robot_vuelve_a_contestar() -> None:
    reloj, pasarela = [AHORA], Servidor(200, 500).pasarela()
    avisos = AsyncMock()
    devuelta = _mensaje("Hola", numero=56, modificada=(AHORA + timedelta(seconds=5)).timestamp())
    en_espera: list[asyncio.Task[str]] = []

    async def _correo_lento(*_: Any, **__: Any) -> None:
        en_espera.append(asyncio.create_task(robot.procesar(devuelta)))
        await asyncio.sleep(0)
        reloj[0] += timedelta(seconds=20)

    avisos.avisar_falla.side_effect = _correo_lento
    atender = AtenderMensaje(ResponderPorReglas(), pasarela, AsyncMock(), lambda: reloj[0], cuenta="1")
    falla = AtenderFalla(pasarela, avisos, lambda: reloj[0])
    robot = ChatwootWebhookController("secreto", atender, falla, logging.getLogger("prueba.chat"), lambda: reloj[0])
    assert await robot.procesar(_mensaje()) == "error"
    assert not (await en_espera[0]).startswith("ignorado")
    assert not (await robot.procesar(devuelta)).startswith("ignorado")


async def test_una_fecha_con_otro_formato_no_impide_atender() -> None:
    assert await _robot(Servidor(), Correo()).procesar(_mensaje(modificada="ayer")) == "saludado"


async def test_la_medicion_cuenta_las_derivadas_por_una_falla(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.INFO)
    await _robot(Servidor(200, 500), Correo()).procesar(_mensaje())
    resultado = medir_contencion(caplog.text.splitlines())
    assert (resultado.total, resultado.derivadas, resultado.resueltas) == (1, 1, 0)


async def test_el_turno_dura_mientras_haya_mensajes_en_espera() -> None:
    # El primero sale bien, el segundo falla y el tercero llega con el segundo en curso.
    servidor, correo = Servidor(200, 200, 200, 500), Correo()
    robot = _robot(servidor, correo)

    async def tercero() -> str:
        while len(servidor.pedidos) < 3:  # noqa: ASYNC110 — cede el turno hasta que el segundo esté en curso.
            await asyncio.sleep(0)
        return await robot.procesar(_mensaje("Hola", numero=57))

    resultados = await asyncio.gather(
        robot.procesar(_mensaje()), robot.procesar(_mensaje("Factor de potencia", numero=56)), tercero()
    )
    assert resultados == ["saludado", "error", "ignorado:conversacion_derivada"]


async def test_un_mensaje_ilegible_espera_turno_y_tambien_deriva() -> None:
    servidor, correo = Servidor(), Correo()
    robot = _robot(servidor, correo)
    resultados = await asyncio.gather(
        robot.procesar(_mensaje()),
        robot.procesar(_mensaje({"raro": 1}, numero=56)),
        robot.procesar(_mensaje("Hola", numero=57)),
    )
    assert resultados == ["saludado", "payload_invalido", "ignorado:conversacion_derivada"]
    assert servidor.rutas()[-1] == "toggle_status"


@pytest.mark.parametrize("cuerpo", [b"no es json", b"[]", b'{"event": "message_created", "message_type": 3}'])
async def test_un_evento_ilegible_que_no_es_del_visitante_no_avisa(cuerpo: bytes) -> None:
    correo = Correo()
    assert await _robot(Servidor(), correo).procesar(cuerpo) == "payload_invalido"
    assert not correo.enviados


async def test_avisa_una_vez_por_conversacion_y_de_nuevo_pasada_la_ventana() -> None:
    avisos, reloj = AvisosEnMemoria(), [AHORA]
    falla = AtenderFalla(AsyncMock(), avisos, lambda: reloj[0])
    for conversacion in (12, 12, 13):
        await falla.ejecutar(conversacion, "HTTP 401")
    assert avisos.avisadas == [12, 13]
    reloj[0] += ENTRE_AVISOS + timedelta(seconds=1)
    await falla.ejecutar(12, "HTTP 401")
    assert avisos.avisadas == [12, 13, 12]


async def test_avisa_de_nuevo_si_antes_quedo_abierta_y_ahora_no() -> None:
    conversaciones, avisos = AsyncMock(), AvisosEnMemoria()
    falla = AtenderFalla(conversaciones, avisos, lambda: AHORA)
    assert await falla.ejecutar(12, "HTTP 500")
    conversaciones.derivar.side_effect = httpx.ConnectError("x")
    for _ in range(2):
        assert not await falla.ejecutar(12, "HTTP 401")
    assert avisos.avisadas == [12, 12]


async def test_el_ultimo_estado_conocido_decide_si_se_avisa_de_nuevo() -> None:
    conversaciones, avisos = AsyncMock(), AvisosEnMemoria()
    conversaciones.derivar.side_effect = [httpx.ConnectError("x"), None, httpx.ConnectError("x")]
    falla = AtenderFalla(conversaciones, avisos, lambda: AHORA)
    assert [await falla.ejecutar(12, "HTTP 500") for _ in range(3)] == [None, AHORA, None]
    assert avisos.avisadas == [12, 12]


async def test_el_correo_se_reintenta() -> None:
    correo = Correo(fallas=2)
    await AvisoPorCorreo(correo, esperar=_sin_espera).avisar_falla(12, "HTTP 500", abierta=True)
    assert len(correo.enviados) == 1


@pytest.mark.parametrize("correo", [None, Correo(fallas=3)])
async def test_si_el_aviso_no_sale_queda_en_el_registro_y_se_vuelve_a_intentar(
    correo: Correo | None, caplog: pytest.LogCaptureFixture
) -> None:
    falla = AtenderFalla(AsyncMock(), AvisoPorCorreo(correo, esperar=_sin_espera), lambda: AHORA)
    await falla.ejecutar(12, "HTTP 401")
    assert "NADIE FUE AVISADO de la conversación 12" in caplog.text
    await falla.ejecutar(12, "HTTP 401")
    assert len(correo.enviados if correo else []) == (1 if correo else 0)


# --- Comprobación al arrancar ---


def _chatwoot(acepta: str = "bueno", canal: str = "canal", **extra: Any) -> Callable[..., Any]:
    """Contesta como Chatwoot v4.21.0 a las dos lecturas."""

    def atender(pedido: httpx.Request) -> httpx.Response:
        assert pedido.method == "GET"
        ruta = pedido.url.path
        if ruta.startswith("/public/"):
            datos = {"identity_validation_enabled": extra.get("identidad", False)}
            return httpx.Response(200 if ruta.endswith(f"/{canal}") else 404, json=datos)
        if pedido.headers["api_access_token"] != acepta:
            return httpx.Response(401, json={"error": "Invalid Access Token"})
        if ruta.split("/")[4] == "2":
            return httpx.Response(401, json={"error": "Bot is not authorized to access this account"})
        return httpx.Response(404, json={"error": "Resource could not be found"})

    return atender


def _roto(_: httpx.Request) -> httpx.Response:
    return httpx.Response(500)


async def _problemas(atender: Callable[..., Any], cuenta: str = "1") -> str:
    comprobacion = ComprobacionChatwoot(
        URL, cuenta, "bueno", "canal", esperar=_sin_espera, transporte=httpx.MockTransport(atender)
    )
    return " | ".join(await comprobacion.problemas())


@pytest.mark.parametrize("cuenta", ["1", "99"])
async def test_sin_errores_a_la_vista_no_hay_problemas(cuenta: str) -> None:
    """La cuenta 99 no existe y Chatwoot no lo distingue: no se da por mala ni por buena."""
    assert await _problemas(_chatwoot(), cuenta) == ""


@pytest.mark.parametrize(
    ("atender", "cuenta", "esperado"),
    [
        (_chatwoot(acepta="otro"), "1", "CHATWOOT_BOT_TOKEN no es válido"),
        (_chatwoot(), "2", "CHATWOOT_ACCOUNT_ID no es la cuenta"),
        (_chatwoot(canal="otro"), "1", "CHATWOOT_INBOX_IDENTIFIER no corresponde"),
        (_chatwoot(identidad=True), "1", "validar la identidad"),
        (_roto, "1", "HTTP 500"),
    ],
)
async def test_cada_error_de_configuracion_se_nombra(atender: Callable[..., Any], cuenta: str, esperado: str) -> None:
    assert esperado in await _problemas(atender, cuenta)


async def test_chatwoot_caido_al_arrancar_se_informa() -> None:
    def caido(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("x")

    assert "no responde" in await _problemas(caido)


def _encender(monkeypatch: pytest.MonkeyPatch, robot: bool = True) -> None:
    monkeypatch.setattr(config, "ES_WHATSAPP", False)
    monkeypatch.setattr(config, "CHATWOOT_API_URL", URL)
    monkeypatch.setattr(config, "CHATWOOT_INBOX_IDENTIFIER", "canal")
    monkeypatch.setattr(config, "CHATWOOT_BOT_TOKEN", "bueno" if robot else "")
    monkeypatch.setattr(config, "CHAT_BOT_HABILITADO", robot)


async def test_con_el_chat_apagado_no_se_comprueba_nada(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "ES_WHATSAPP", True)
    comprobacion = AsyncMock()
    monkeypatch.setattr(composicion, "ComprobacionChatwoot", comprobacion)
    await composicion.comprobar_chat()
    comprobacion.assert_not_called()


async def test_panel_sin_robot_queda_en_el_registro(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _encender(monkeypatch, robot=False)
    await composicion.comprobar_chat()
    assert "CHATWOOT_BOT_TOKEN" in caplog.text


async def test_un_error_inesperado_al_comprobar_no_baja_la_web(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    _encender(monkeypatch)

    def romper(*_: Any) -> None:
        raise RuntimeError("bueno")

    monkeypatch.setattr(composicion, "ComprobacionChatwoot", romper)
    await composicion.comprobar_chat()
    assert "CONFIGURACIÓN: no se pudo comprobar la configuración (RuntimeError)" in caplog.text
    assert "bueno" not in caplog.text


@pytest.mark.parametrize("problemas", [[], ["algo está mal"]])
async def test_el_registro_dice_que_se_comprobo_y_que_falta(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, problemas: list[str]
) -> None:
    _encender(monkeypatch)
    monkeypatch.setattr(composicion, "_problemas_del_chat", AsyncMock(return_value=problemas))
    with caplog.at_level(logging.INFO):
        await composicion.comprobar_chat()
    assert "Se comprueba con el primer mensaje: que la cuenta exista" in caplog.text
    assert ("Configuración comprobada" in caplog.text) is not bool(problemas)
    assert ("CONFIGURACIÓN: algo está mal" in caplog.text) is bool(problemas)
