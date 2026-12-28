"""src/domain/chat/ports.py — Puertos del bot de atención por chat."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import Any

from src.domain.chat.entities import (
    ContextoChat,
    ConversacionLeida,
    Espera,
    EstadoChat,
    MensajeBot,
    Prioridad,
    Respuesta,
)


class ResponderGateway(ABC):
    """Decide qué contesta el bot. Hoy son reglas guiadas; más adelante puede ser un modelo de IA."""

    @abstractmethod
    def responder(self, estado: EstadoChat, entrada: str, contexto: ContextoChat) -> Respuesta:
        raise NotImplementedError


class ConversacionesGateway(ABC):
    """Puerto de salida hacia el chat (Chatwoot): leer, enviar, guardar datos y pasar a una persona."""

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

    @abstractmethod
    async def leer(self, conversacion_id: int) -> ConversacionLeida | None:
        """None si ya no existe."""
        raise NotImplementedError

    @abstractmethod
    async def anotar(self, conversacion_id: int, texto: str) -> None:
        """Nota privada: el visitante no la ve."""
        raise NotImplementedError


class AvisosGateway(ABC):
    """Aviso al equipo por un camino que no pasa por el chat. `datos` es lo que dejó la persona, un renglón por dato."""

    @abstractmethod
    async def avisar_falla(self, conversacion_id: int, error: str, *, abierta: bool) -> None:
        """`error` es el tipo de falla. Nunca lleva datos del visitante."""
        raise NotImplementedError

    @abstractmethod
    async def avisar_inactividad(self, conversacion_id: int, minutos: int, datos: str) -> None:
        raise NotImplementedError

    @abstractmethod
    async def avisar_completa(self, conversacion_id: int, datos: str) -> None:
        """Pasó a una persona con lo que contestó después de dejar el contacto."""
        raise NotImplementedError

    @abstractmethod
    async def avisar_sin_contacto(self, conversacion_id: int, datos: str) -> None:
        """Pasó a una persona sin dejar contacto: no hubo aviso de consulta nueva."""
        raise NotImplementedError

    @abstractmethod
    async def avisar_reapertura(self, conversacion_id: int) -> None:
        """Volvió a escribir con el recorrido terminado."""
        raise NotImplementedError


class EsperasRepository(ABC):
    """Conversaciones en las que el robot espera una respuesta. Sobrevive a un reinicio."""

    @abstractmethod
    async def anotar(self, conversacion_id: int, vence: datetime) -> None:
        """Una por conversación: anotar de nuevo la renueva."""
        raise NotImplementedError

    @abstractmethod
    async def tomar_vencida(self, ahora: datetime, plazo: timedelta) -> Espera | None:
        """Una vencida que nadie más esté pasando. Queda tomada durante `plazo`."""
        raise NotImplementedError

    @abstractmethod
    async def postergar(self, espera: Espera, vence: datetime) -> None:
        """Sin efecto si la espera ya se renovó."""
        raise NotImplementedError

    @abstractmethod
    async def borrar(self, espera: Espera) -> None:
        """Sin efecto si la espera ya se renovó."""
        raise NotImplementedError

    @abstractmethod
    async def descartar_anteriores(self, limite: datetime) -> int:
        raise NotImplementedError
