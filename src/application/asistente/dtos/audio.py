"""src/application/asistente/dtos/audio.py — Módulo asistente DataMaq."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from dataclasses import dataclass

from src.domain.asistente.value_objects import SenalAudio


@dataclass(frozen=True, slots=True)
class ClasificarAudioRequest:
    """Entrada para clasificar una señal de audio PCM."""

    senal: SenalAudio


@dataclass(frozen=True, slots=True)
class ClasificarAudioResponse:
    """Etiqueta predicha y confianza normalizada en [0.0, 1.0]."""

    etiqueta: str
    confianza: float
