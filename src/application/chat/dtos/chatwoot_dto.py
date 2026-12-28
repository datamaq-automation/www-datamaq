"""src/application/chat/dtos/chatwoot_dto.py — Payload del webhook del Agent Bot de Chatwoot (v4.21.0) y su lectura."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import cast

from pydantic import BaseModel, ConfigDict, Field


class _Base(BaseModel):
    model_config = ConfigDict(extra="ignore")


class RemitenteDTO(_Base):
    id: int | None = None
    type: str | None = None


class ConversacionDTO(_Base):
    """En el webhook `id` es el display_id, que es el que usa la API de la cuenta."""

    id: int
    status: str | None = None
    custom_attributes: dict[str, object] = Field(default_factory=dict[str, object])
    updated_at: object = None
    """Segundos. Sin tipo a propósito: otro formato no puede volver ilegible el mensaje."""
    created_at: object = None


class EventoChatwootDTO(_Base):
    event: str
    id: int | None = None
    message_type: str | None = None
    content: str | None = None
    content_type: str | None = None
    content_attributes: dict[str, object] = Field(default_factory=dict[str, object])
    attachments: list[object] | None = None
    """Archivos del mensaje (`Message#webhook_data` de Chatwoot v4.21.0); solo importa si hay alguno."""
    private: bool | None = False
    sender: RemitenteDTO | None = None
    conversation: ConversacionDTO | None = None


@dataclass(frozen=True)
class EntradaChat:
    """Un mensaje del visitante que el bot debe atender."""

    conversacion_id: int
    mensaje_id: str
    texto: str
    atributos: dict[str, object]
    desde_seleccion: bool
    con_adjunto: bool = False
    modificada: datetime | None = None
    """Cuándo cambió por última vez la conversación: dice de cuándo es el estado que trae el aviso."""
    creada: datetime | None = None


def _fecha(segundos: object) -> datetime | None:
    try:
        return datetime.fromtimestamp(cast(float, segundos), UTC)
    except (TypeError, ValueError, OverflowError, OSError):
        return None


def _valor_elegido(content_attributes: dict[str, object]) -> str:
    """La opción que eligió el visitante: `submitted_values` trae un objeto o una lista de objetos."""
    elegido: object = content_attributes.get("submitted_values")
    if isinstance(elegido, list) and elegido:
        elegido = cast("list[object]", elegido)[0]
    if isinstance(elegido, dict):
        datos = cast("dict[str, object]", elegido)
        return str(datos.get("value") or datos.get("title") or "")
    return ""


def _de_mensaje(evento: EventoChatwootDTO, conversacion: ConversacionDTO, remitente: str) -> EntradaChat | str:
    if evento.message_type != "incoming":
        return "no_entrante"
    if remitente in ("agent_bot", "user"):
        return "remitente_no_visitante"
    texto = (evento.content or "").strip()
    con_adjunto = bool(evento.attachments)
    if not texto and not con_adjunto:
        return "sin_texto"
    return EntradaChat(
        conversacion.id,
        str(evento.id),
        texto,
        conversacion.custom_attributes,
        False,
        con_adjunto,
        _fecha(conversacion.updated_at),
        _fecha(conversacion.created_at),
    )


def _de_seleccion(evento: EventoChatwootDTO, conversacion: ConversacionDTO) -> EntradaChat | str:
    if evento.content_type != "input_select":
        return "actualizacion_irrelevante"
    elegido = _valor_elegido(evento.content_attributes)
    if not elegido:
        return "sin_seleccion"
    return EntradaChat(
        conversacion.id,
        f"u{evento.id}",
        elegido,
        conversacion.custom_attributes,
        True,
        modificada=_fecha(conversacion.updated_at),
        creada=_fecha(conversacion.created_at),
    )


def interpretar_abierta(evento: EventoChatwootDTO) -> EntradaChat | None:
    """Un mensaje escrito por el visitante en una conversación que ya pasó a una persona."""
    conversacion = evento.conversation
    if conversacion is None or evento.id is None or conversacion.status != "open":
        return None
    if evento.private or evento.event != "message_created":
        return None
    entrada = _de_mensaje(evento, conversacion, (evento.sender.type if evento.sender else None) or "")
    return entrada if isinstance(entrada, EntradaChat) else None


def interpretar(evento: EventoChatwootDTO) -> EntradaChat | str:
    """Devuelve la entrada a atender, o el motivo (texto) por el que se ignora el evento."""
    conversacion = evento.conversation
    if conversacion is None or evento.id is None:
        return "sin_conversacion"
    if conversacion.status != "pending":
        return "conversacion_no_pendiente"
    if evento.private:
        return "nota_privada"
    if evento.event == "message_created":
        return _de_mensaje(evento, conversacion, (evento.sender.type if evento.sender else None) or "")
    if evento.event == "message_updated":
        return _de_seleccion(evento, conversacion)
    return "evento_no_atendido"
