"""src/application/asistente/dtos/conversacion.py — Módulo asistente DataMaq."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from dataclasses import dataclass

from src.domain.asistente.value_objects import Respuesta, Slots


@dataclass(frozen=True, slots=True)
class Turno:
    """Resultado de un turno de conversación expuesto hacia adaptadores."""

    id: str
    estado: str
    respuesta: Respuesta
    slots: Slots
    motivo_derivacion: str | None = None
    fue_entendido: bool = True
