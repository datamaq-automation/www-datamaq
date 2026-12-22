"""Puertos del dominio del asistente conversacional DataMaq."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Protocol

from src.domain.asistente.entities import Conversacion
from src.domain.asistente.value_objects import CatalogoDataMaq, MensajeOperador


class TarifasGateway(Protocol):
    """Provee el catálogo de servicios y tarifas aprobadas desde data/content/planes.yaml."""

    def catalogo(self) -> CatalogoDataMaq:
        ...


class ConversacionesRepository(Protocol):
    """Persistencia de conversaciones y mensajes no entendidos."""

    def guardar(self, id_: str, conversacion: Conversacion, momento: datetime) -> None:
        ...

    def obtener(self, id_: str) -> Conversacion | None:
        ...

    def registrar_no_entendido(self, texto: str, momento: datetime) -> None:
        ...


class EstadoChatwootRepository(Protocol):
    """Persistencia de vínculos sesión local <-> conversación remota de Chatwoot."""

    def vincular(self, sesion_id: str, remota_id: str, source_id: str) -> None:
        ...

    def remota_de(self, sesion_id: str) -> str | None:
        ...

    def source_de(self, sesion_id: str) -> str | None:
        ...

    def sesion_de(self, remota_id: str) -> str | None:
        ...

    def encolar(self, sesion_id: str, mensaje: MensajeOperador) -> bool:
        ...

    def entrantes(self, sesion_id: str, desde: int) -> tuple[list[MensajeOperador], int]:
        ...


class CanalChatwootGateway(Protocol):
    """Puente bidireccional entre el widget web y Chatwoot."""

    @property
    def estado(self) -> EstadoChatwootRepository:
        ...

    def iniciar_conversacion(self, sesion_id: str) -> str | None:
        ...

    def enviar_mensaje(self, sesion_id: str, contenido: str, *, tipo: str = "incoming") -> None:
        ...

    def enviar_audio(self, sesion_id: str, audio_wav: bytes, nombre: str = "consulta.wav") -> None:
        ...

    def actualizar_contacto(
        self,
        sesion_id: str,
        *,
        nombre: str,
        email: str,
        celular: str,
        atributos: Mapping[str, object] | None = None,
    ) -> None:
        ...

    def mensajes_operador(self, sesion_id: str, *, desde: int = 0) -> tuple[list[MensajeOperador], int]:
        ...


class ResponderAgentBotGateway(Protocol):
    """Publicación de respuestas y etiquetas desde el Agent Bot hacia Chatwoot."""

    def responder(self, conversacion_remota_id: str, contenido: str) -> str | None:
        ...

    def etiquetar(self, conversacion_remota_id: str, etiqueta: str) -> None:
        ...

    def leer_etiquetas(self, conversacion_remota_id: str) -> frozenset[str] | None:
        ...
