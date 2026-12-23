"""src/adapters/asistente/controllers/metricas.py — Módulo asistente DataMaq."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ContadoresController:
    """Contadores en memoria de eventos procesados por el asistente y Agent Bot."""

    valores: dict[str, int] = field(default_factory=lambda: dict[str, int]())

    def inc(self, clave: str, delta: int = 1) -> None:
        self.valores[clave] = self.valores.get(clave, 0) + delta

    def snapshot(self) -> dict[str, int]:
        return dict(self.valores)


CONTADORES_AGENT_BOT = ContadoresController()
