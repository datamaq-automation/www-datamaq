"""Repositorio en memoria para vínculo sesión web <-> Chatwoot (fallback/tests)."""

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
        return self._remotas.get(sesion_id)

    def source_de(self, sesion_id: str) -> str | None:
        return self._sources.get(sesion_id)

    def sesion_de(self, remota_id: str) -> str | None:
        return self._sesiones.get(remota_id)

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
