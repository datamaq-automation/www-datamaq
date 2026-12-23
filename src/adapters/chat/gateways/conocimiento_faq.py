"""src/adapters/chat/gateways/conocimiento_faq.py — Preguntas frecuentes y avisos de data/asistente/."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from collections.abc import Mapping

from src.domain.asistente.services.dialogo import IndiceFaq, normalizar
from src.domain.chat.entities import RespuestaConocida


class ConocimientoFaq:
    """Lo que el bot puede contestar sin una persona. Busca por parecido entre las formas de preguntar y devuelve el texto publicado."""

    def __init__(self, indice: IndiceFaq | None, textos: Mapping[str, str]) -> None:
        self._indice = indice
        self._textos = textos

    def responder_pregunta(self, texto: str) -> RespuestaConocida | None:
        coincidencia = self._indice.buscar(normalizar(texto)) if self._indice else None
        if coincidencia is None:
            return None
        respuesta = self._textos.get(f"faq_{coincidencia.id}")
        return RespuestaConocida(coincidencia.id, respuesta) if respuesta else None

    def aviso_fuera_de_alcance(self) -> str:
        return self._textos["aviso_t1"]

    def aviso_fuera_de_zona(self) -> str:
        return self._textos["aviso_fuera_de_zona"]
