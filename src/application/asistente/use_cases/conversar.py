"""src/application/asistente/use_cases/conversar.py — Caso de uso principal de conversación."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import secrets
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from typing import Final

from src.application.asistente.dtos.conversacion import Turno
from src.domain.asistente.entities import Conversacion, Paso, responder
from src.domain.asistente.ports import ConversacionesRepository
from src.domain.asistente.services.dialogo import IndiceFaq, clasificar, extraer, normalizar
from src.domain.asistente.services.ngrams import ClasificadorNGrams
from src.domain.asistente.value_objects import CatalogoDataMaq, Respuesta, Slots, TextoNormalizado

MAXIMO_MENSAJES: Final = 30


class ConversarUseCase:
    """Orquesta turnos de diálogo, búsqueda FAQ y persistencia de conversaciones."""

    def __init__(
        self,
        repositorio: ConversacionesRepository,
        *,
        catalogo: CatalogoDataMaq,
        ahora: Callable[[], datetime],
        faq: IndiceFaq | None = None,
        clasificador_ngrams: ClasificadorNGrams | None = None,
        umbral_ngrams: float = 0.45,
        nuevo_id: Callable[[], str] = lambda: secrets.token_urlsafe(16),
    ) -> None:
        self._repo = repositorio
        self._catalogo = catalogo
        self._ahora = ahora
        self._faq = faq
        self._ngrams = clasificador_ngrams
        self._umbral_ngrams = umbral_ngrams
        self._nuevo_id = nuevo_id

    def iniciar(self) -> Turno:
        """Crea y persiste una nueva conversación en estado inicial."""
        id_ = self._nuevo_id()
        conv = Conversacion()
        self._repo.guardar(id_, conv, self._ahora())
        return Turno(
            id=id_,
            estado=conv.estado,
            respuesta=Respuesta(clave="bienvenida"),
            slots=conv.slots,
            motivo_derivacion=conv.motivo_derivacion,
            fue_entendido=True,
        )

    def estado_actual(self, id_: str) -> str | None:
        """Devuelve el estado actual de la conversación si existe."""
        conv = self._repo.obtener(id_)
        return conv.estado if conv is not None else None

    def _resolver_intencion(self, limpio: str, intencion_base: str) -> str:
        if intencion_base == "otro" and self._ngrams is not None:
            etiqueta_ng, confianza_ng = self._ngrams.predecir_con_confianza(limpio)
            if confianza_ng >= self._umbral_ngrams:
                return etiqueta_ng
        return intencion_base

    def _intentar_faq(self, id_: str, conv: Conversacion, texto_limpio: TextoNormalizado, slots: Slots) -> Turno | None:
        if self._faq is None or conv.estado not in {"saludo", "consulta"}:
            return None
        hit = self._faq.buscar(texto_limpio)
        if hit is None:
            return None
        actualizada = replace(
            conv,
            estado="consulta" if conv.estado == "saludo" else conv.estado,
            mensajes=conv.mensajes + 1,
            slots=_combinar_slots(conv.slots, slots),
        )
        self._repo.guardar(id_, actualizada, self._ahora())
        return Turno(
            id=id_,
            estado=actualizada.estado,
            respuesta=Respuesta(clave=f"faq_{hit.id}", faq_id=hit.id),
            slots=actualizada.slots,
            motivo_derivacion=actualizada.motivo_derivacion,
            fue_entendido=True,
        )

    def _derivar_por_limite(self, id_: str, conv: Conversacion) -> Turno:
        derivada = replace(conv, estado="derivada", motivo_derivacion="max_mensajes")
        self._repo.guardar(id_, derivada, self._ahora())
        return Turno(
            id=id_,
            estado=derivada.estado,
            respuesta=Respuesta(clave="derivar_persona"),
            slots=derivada.slots,
            motivo_derivacion=derivada.motivo_derivacion,
            fue_entendido=True,
        )

    def mensaje(self, id_: str, texto: str) -> Turno | None:
        """Procesa un mensaje del usuario y retorna el turno actualizado."""
        conv = self._repo.obtener(id_)
        if conv is None:
            return None
        if conv.mensajes >= MAXIMO_MENSAJES and conv.estado not in {"cierre", "derivada"}:
            return self._derivar_por_limite(id_, conv)

        norm = normalizar(texto)
        slots = extraer(norm, self._catalogo)
        intencion = self._resolver_intencion(norm.limpio, clasificar(norm, slots))
        if intencion != "persona":
            turno_faq = self._intentar_faq(id_, conv, norm, slots)
            if turno_faq is not None:
                return turno_faq

        paso: Paso = responder(conv, norm, slots, intencion, self._catalogo)
        fue_entendido = paso.respuesta.clave not in {
            "derivar_no_entiende",
            "no_entendido",
        } and not paso.respuesta.clave.startswith("aclarar_")
        if not fue_entendido and norm.enmascarado:
            self._repo.registrar_no_entendido(norm.enmascarado, self._ahora())

        self._repo.guardar(id_, paso.conversacion, self._ahora())
        return Turno(
            id=id_,
            estado=paso.conversacion.estado,
            respuesta=paso.respuesta,
            slots=paso.conversacion.slots,
            motivo_derivacion=paso.conversacion.motivo_derivacion,
            fue_entendido=fue_entendido,
        )


def _combinar_slots(base: Slots, extra: Slots) -> Slots:
    return Slots(
        servicio=extra.servicio or base.servicio,
        tarifa=extra.tarifa or base.tarifa,
        zona=extra.zona or base.zona,
        contacto=extra.contacto or base.contacto,
    )


Conversar = ConversarUseCase
