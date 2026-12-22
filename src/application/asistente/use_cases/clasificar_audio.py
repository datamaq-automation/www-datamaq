"""src/application/asistente/use_cases/clasificar_audio.py — Módulo asistente DataMaq."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from src.application.asistente.dtos.audio import ClasificarAudioRequest, ClasificarAudioResponse
from src.domain.asistente.services.espectro import extraer_mfcc
from src.domain.asistente.services.habla import normalizar_amplitud, recortar_silencios
from src.domain.asistente.services.hmm import ClasificadorHMM


class ClasificarAudioUseCase:
    """Preprocesa la señal WAV y clasifica la intención hablada."""

    def __init__(self, modelo: ClasificadorHMM) -> None:
        self._modelo = modelo

    def execute(self, request: ClasificarAudioRequest) -> ClasificarAudioResponse | None:
        """Devuelve la predicción HMM o None si la señal no contiene voz útil."""
        recortada = recortar_silencios(request.senal)
        if not recortada.muestras:
            return None
        normalizada = normalizar_amplitud(recortada)
        tramas = extraer_mfcc(normalizada)
        if not tramas:
            return None
        pred = self._modelo.predecir_con_confianza(tramas)
        return ClasificarAudioResponse(etiqueta=pred.etiqueta, confianza=pred.confianza)
