"""src/adapters/asistente/controllers/estados_bot.py — Controladores de estado del Agent Bot."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class EstadoBotController:
    """Estado de atención del bot para una conversación remota en Chatwoot."""

    sesion_id: str
    silenciado: bool = False
    ids_propios: set[str] = field(default_factory=lambda: set[str]())


class EstadosBotMemoriaController:
    """Almacén en memoria de estados del Agent Bot por conversación remota."""

    def __init__(self) -> None:
        self._estados: dict[str, EstadoBotController] = {}

    def obtener(self, remota_id: str) -> EstadoBotController | None:
        clave = remota_id.strip()
        return self._estados.get(clave) if clave else None

    def guardar(self, remota_id: str, estado: EstadoBotController) -> None:
        self._estados[remota_id.strip()] = estado


class EstadoCompartidoBotController:
    """Permite compartir el estado de silenciamiento entre webhook de widget y Agent Bot."""

    def __init__(self) -> None:
        self._silenciadas: set[str] = set()

    def silenciar(self, remota_id: str) -> None:
        self._silenciadas.add(remota_id)

    def esta_silenciada(self, remota_id: str) -> bool:
        return remota_id in self._silenciadas
