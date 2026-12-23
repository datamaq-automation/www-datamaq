"""src/infrastructure/fastapi/routers/asistente/notificador_ws.py — Módulo asistente DataMaq."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import asyncio


class NotificadorWs:
    """Publica mensajes hacia clientes WebSocket suscriptos por sesion_id."""

    def __init__(self) -> None:
        self._colas: dict[str, set[asyncio.Queue[dict[str, str]]]] = {}

    def suscribir(self, sesion_id: str) -> asyncio.Queue[dict[str, str]]:
        cola: asyncio.Queue[dict[str, str]] = asyncio.Queue(maxsize=32)
        self._colas.setdefault(sesion_id, set()).add(cola)
        return cola

    def desuscribir(self, sesion_id: str, cola: asyncio.Queue[dict[str, str]]) -> None:
        suscriptores = self._colas.get(sesion_id)
        if not suscriptores:
            return
        suscriptores.discard(cola)
        if not suscriptores:
            self._colas.pop(sesion_id, None)

    def notificar(self, sesion_id: str, payload: dict[str, str]) -> None:
        for cola in list(self._colas.get(sesion_id, set())):
            try:
                cola.put_nowait(payload)
            except asyncio.QueueFull:
                pass
