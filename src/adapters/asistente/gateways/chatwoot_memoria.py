"""src/adapters/asistente/gateways/chatwoot_memoria.py — Repositorio en memoria para vínculo Chatwoot."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from src.domain.asistente.ports import EstadoChatwootRepository
from src.domain.asistente.value_objects import MensajeOperador


class EstadoChatwootEnMemoria(EstadoChatwootRepository):
    """Implementación en memoria de EstadoChatwootRepository."""

    def __init__(self) -> None:
        self._remotas: dict[str, str] = {}
        self._sources: dict[str, str] = {}
        self._sesiones: dict[str, str] = {}
        self._colas: dict[str, list[MensajeOperador]] = {}
        self._vistos: dict[str, set[str]] = {}

    def vincular(self, sesion_id: str, remota_id: str, source_id: str) -> None:
        self._remotas[sesion_id] = remota_id
        self._sources[sesion_id] = source_id
        self._sesiones[remota_id] = sesion_id

    def remota_de(self, sesion_id: str) -> str | None:
        clave = sesion_id.strip()
        return self._remotas.get(clave) if clave else None

    def source_de(self, sesion_id: str) -> str | None:
        clave = sesion_id.strip()
        return self._sources.get(clave) if clave else None

    def sesion_de(self, remota_id: str) -> str | None:
        clave = remota_id.strip()
        return self._sesiones.get(clave) if clave else None

    def encolar(self, sesion_id: str, mensaje: MensajeOperador) -> bool:
        vistos = self._vistos.setdefault(sesion_id, set())
        if mensaje.id_remoto in vistos:
            return False
        vistos.add(mensaje.id_remoto)
        self._colas.setdefault(sesion_id, []).append(mensaje)
        return True

    def entrantes(self, sesion_id: str, desde: int) -> tuple[list[MensajeOperador], int]:
        cola = self._colas.get(sesion_id, [])
        if desde >= len(cola):
            return ([], len(cola))
        return (list(cola[desde:]), len(cola))
