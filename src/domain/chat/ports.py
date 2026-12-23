"""src/domain/chat/ports.py — Puertos del bot de atención por chat."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from abc import ABC, abstractmethod
from typing import Any

from src.domain.chat.entities import ContextoChat, EstadoChat, MensajeBot, Prioridad, Respuesta, RespuestaConocida


class ResponderGateway(ABC):
    """Decide qué contesta el bot. Hoy son reglas guiadas; más adelante puede ser un modelo de IA."""

    @abstractmethod
    def responder(self, estado: EstadoChat, entrada: str, contexto: ContextoChat) -> Respuesta:
        raise NotImplementedError


class ConocimientoGateway(ABC):
    """Lo que el bot puede contestar sin una persona. Solo textos ya aprobados."""

    @abstractmethod
    def responder_pregunta(self, texto: str) -> RespuestaConocida | None:
        raise NotImplementedError

    @abstractmethod
    def aviso_fuera_de_alcance(self) -> str:
        raise NotImplementedError


class ConversacionesGateway(ABC):
    """Puerto de salida hacia el chat (Chatwoot): enviar, guardar datos y pasar a una persona."""

    @abstractmethod
    async def enviar(self, conversacion_id: int, mensaje: MensajeBot) -> None:
        raise NotImplementedError

    @abstractmethod
    async def guardar_atributos(self, conversacion_id: int, atributos: dict[str, Any]) -> None:
        raise NotImplementedError

    @abstractmethod
    async def derivar(self, conversacion_id: int, etiquetas: list[str], prioridad: Prioridad | None = None) -> None:
        """Pasa la conversación a una persona (estado `open`), la etiqueta y le pone prioridad."""
        raise NotImplementedError
