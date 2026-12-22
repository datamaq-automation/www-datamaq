"""src/application/chat/mappers/chat_mapper.py — Estado del bot en los atributos de la conversación de Chatwoot."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from typing import Any

from src.domain.chat.entities import EstadoChat, Paso, titulo_de_linea

PREFIJO = "bot_"
_CAMPOS = ("linea", "localidad", "nombre", "empresa", "contacto", "descripcion", "ultimo_mensaje", "eco")


def estado_desde_atributos(atributos: dict[str, Any]) -> EstadoChat:
    """Reconstruye el estado."""
    try:
        paso = Paso(str(atributos.get(f"{PREFIJO}paso") or Paso.INICIO.value))
    except ValueError:
        paso = Paso.INICIO
    valores = {campo: str(atributos.get(f"{PREFIJO}{campo}") or "") for campo in _CAMPOS}
    return EstadoChat(paso=paso, **valores)


def atributos_desde_estado(estado: EstadoChat) -> dict[str, Any]:
    atributos: dict[str, Any] = {f"{PREFIJO}paso": estado.paso.value}
    atributos.update({f"{PREFIJO}{campo}": getattr(estado, campo) for campo in _CAMPOS})
    return atributos


def atributos_de_registro(estado: EstadoChat) -> dict[str, Any]:
    """Campos del registro de consultas (FR-16) para usar Chatwoot como CRM."""
    return {
        "linea_servicio": titulo_de_linea(estado.linea) if estado.linea else "",
        "localidad": estado.localidad,
        "estado_consulta": "nuevo",
        "derivada_a": "tecnico",
    }


def etiqueta_de_linea(linea: str) -> list[str]:
    return [f"linea-{linea.replace('_', '-')}"] if linea else []
