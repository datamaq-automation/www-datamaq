"""tests/e2e/chatwoot_falso.py — API pública de Chatwoot v4.21.0 en memoria, con lo que usa el panel de chat."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio
import json
import logging
import re
import time
from typing import Any

import httpx

from src.adapters.chat.controllers.chat_web_controller import ChatWebController
from src.adapters.chat.gateways.bandeja_gateway import BandejaGateway
from src.adapters.chat.gateways.responder_por_reglas import contacto_sin_robot
from src.application.chat.use_cases.registrar_sin_chat import RegistrarSinChat
from src.application.leads.use_cases.submit_lead import SubmitLeadInput, SubmitLeadUseCase
from src.domain.leads.value_objects import LeadSubmissionResult

RUTA = re.compile(r"^/public/api/v1/inboxes/bandeja/contacts(?:/([^/]+)/conversations(?:/(\d+)/messages)?)?$")


class ConsultasFalsas(SubmitLeadUseCase):
    """La base de la web, en memoria."""

    def __init__(self) -> None:
        self.recibidas: list[SubmitLeadInput] = []
        self.estado = "success"
        self.avisos: list[str] = []

    async def execute(self, input: SubmitLeadInput) -> LeadSubmissionResult:  # noqa: A002
        self.recibidas.append(input)
        return LeadSubmissionResult(status=self.estado, lead_id="lead_1", notifications=self.avisos, errors=[])


class ChatwootFalso:
    """`respuestas` son los mensajes que el bot contesta, uno por cada envío del visitante."""

    def __init__(self) -> None:
        self.conversaciones: dict[tuple[str, int], list[dict[str, Any]]] = {}
        self.atributos: list[dict[str, str]] = []
        self.contactos: set[str] = set()
        self.respuestas: list[dict[str, Any]] = []
        self.caido = False
        self.falla: httpx.Response | None = None
        """Lo que contesta el proxy en lugar del CRM: un 502, una página de mantenimiento."""
        self.demora = 0.0
        self.falla_al_crear: httpx.Response | None = None
        self.falla_al_enviar = False
        self.guarda_igual = False
        """Con `falla_al_enviar`: el CRM recibió el mensaje, pero la confirmación no llegó."""
        self.plazo = 6.0
        self.consultas = ConsultasFalsas()
        self._id = 100

    def agregar(self, clave: tuple[str, int], tipo: int, texto: str | None, **extra: Any) -> dict[str, Any]:
        self._id += 1
        mensaje = {"id": self._id, "message_type": tipo, "content": texto, "created_at": int(time.time()), **extra}
        self.conversaciones[clave].append(mensaje)
        return mensaje

    def contestar(self, texto: str, **extra: Any) -> None:
        """Mensaje de una persona del equipo en la última conversación."""
        self.agregar(list(self.conversaciones)[-1], 1, texto, sender={"name": "Interno", "email": "x@y.z"}, **extra)

    def _recibir(self, clave: tuple[str, int], pedido: httpx.Request) -> dict[str, Any]:
        if pedido.headers["content-type"].startswith("multipart/"):
            nombre = re.search(rb'filename="([^"]+)"', pedido.content)
            assert nombre is not None
            url = f"https://chat.example.test/archivos/{nombre[1].decode()}"
            propio = self.agregar(clave, 0, None, attachments=[{"data_url": url}])
        else:
            propio = self.agregar(clave, 0, json.loads(pedido.content)["content"])
        if self.respuestas:
            self.agregar(clave, 1, **self.respuestas.pop(0))
        return propio

    async def atender(self, pedido: httpx.Request) -> httpx.Response:
        await asyncio.sleep(self.demora)
        if self.caido:
            raise httpx.ConnectError("caído")
        if self.falla is not None:
            return httpx.Response(self.falla.status_code, content=self.falla.content)
        partes = RUTA.match(pedido.url.path)
        assert partes is not None, pedido.url.path
        contacto, conversacion = partes[1], partes[2]
        if contacto is None:
            datos = json.loads(pedido.content)
            self.contactos.add(datos["source_id"])
            return httpx.Response(200, json={"id": 1, "source_id": datos["source_id"]})
        if conversacion is None:
            assert contacto in self.contactos
            if self.falla_al_crear is not None:
                return httpx.Response(self.falla_al_crear.status_code)
            clave = (contacto, len(self.conversaciones) + 1)
            self.conversaciones[clave] = []
            self.atributos.append(json.loads(pedido.content)["custom_attributes"])
            return httpx.Response(200, json={"id": clave[1]})
        clave = (contacto, int(conversacion))
        if clave not in self.conversaciones:
            return httpx.Response(404, json={"error": "no"})
        if pedido.method == "GET":
            antes = int(pedido.url.params.get("before") or 2**31)
            return httpx.Response(200, json=[m for m in self.conversaciones[clave] if m["id"] < antes][-20:])
        if self.falla_al_enviar:
            if self.guarda_igual:
                self._recibir(clave, pedido)
            raise httpx.ReadTimeout("tarde")
        return httpx.Response(200, json=self._recibir(clave, pedido))

    def controlador(self) -> ChatWebController:
        transporte = httpx.MockTransport(self.atender)
        registro = logging.getLogger("prueba.chat")
        return ChatWebController(
            BandejaGateway("https://chat.example.test", "bandeja", registro, transporte=transporte),
            RegistrarSinChat(contacto_sin_robot, self.consultas),
            plazo=self.plazo,
            plazo_archivo=self.plazo,
        )
