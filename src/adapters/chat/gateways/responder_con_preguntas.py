"""src/adapters/chat/gateways/responder_con_preguntas.py — Contesta preguntas frecuentes, filtra y prioriza."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re
from dataclasses import replace

from src.adapters.chat.gateways.conocimiento_faq import ConocimientoFaq
from src.adapters.chat.gateways.responder_por_reglas import (
    PIDE_PERSONA,
    elige_linea,
    es_contacto,
    pregunta_pendiente,
    saluda_ahora,
)
from src.domain.chat.entities import (
    FUERA_DE_ALCANCE,
    ContextoChat,
    EstadoChat,
    MensajeBot,
    Paso,
    Prioridad,
    Respuesta,
)
from src.domain.chat.ports import ResponderGateway
from src.domain.chat.value_objects.cobertura import Cobertura

# Una localidad («Pilar») o una descripción se parecen a una pregunta frecuente: solo se contesta lo que se pregunta.
_ES_PREGUNTA = re.compile(
    r"\?|^\s*(¿|qu[eé]\b|cu[aá]nto|cu[aá]l|c[oó]mo|d[oó]nde|en qu[eé]|tienen|hacen|atienden|trabajan|cobran|se puede|"
    r"instalan|dictan|integran|hay que)",
    re.IGNORECASE,
)
_NO_SE_TOMA = re.compile(r"\b(residencial|t1|mi casa|mi departamento|mi depto|mi hogar)\b", re.IGNORECASE)
_URGENTE = re.compile(
    r"\b(urgente|urgencia|parad[ao]s?|par[oó] la|no arranca|sin (luz|energ[ií]a|producci[oó]n)|multas?|"
    r"suspensi[oó]n|cort(e|aron)|quem[oó])\b",
    re.IGNORECASE,
)
_PASOS_DE_DATOS = frozenset({Paso.LOCALIDAD, Paso.NOMBRE, Paso.EMPRESA})
_LINEA_SIN_FILTRO = "limpieza_condensadores_aa"


def _prioridad(estado: EstadoChat) -> Prioridad:
    if estado.alcance == FUERA_DE_ALCANCE:
        return Prioridad.BAJA
    return Prioridad.ALTA if _URGENTE.search(estado.consulta) else Prioridad.MEDIA


class ResponderConPreguntas(ResponderGateway):
    """Envuelve al flujo guiado: contesta lo que ya está escrito y deja el resto como estaba."""

    def __init__(self, guiado: ResponderGateway, conocimiento: ConocimientoFaq, cobertura: Cobertura) -> None:
        self._guiado = guiado
        self._cobertura = cobertura
        self._conocimiento = conocimiento

    def responder(self, estado: EstadoChat, entrada: str, contexto: ContextoChat) -> Respuesta:
        texto = entrada.strip()
        actual, avisos = self._filtrar(estado, texto)
        actual, aviso_de_zona = self._ubicar(actual, texto)
        avisos += aviso_de_zona
        respuesta = self._con_faq(actual, texto, contexto) or self._sin_respuesta(actual, texto, contexto)
        respuesta = respuesta or self._guiado.responder(actual, entrada, contexto)
        if avisos:
            # Primero el saludo, si es el primer mensaje.
            corte = 1 if saluda_ahora(estado, contexto) else 0
            mensajes = (*respuesta.mensajes[:corte], *avisos, *respuesta.mensajes[corte:])
            respuesta = replace(respuesta, mensajes=mensajes)
        return replace(respuesta, prioridad=_prioridad(respuesta.estado)) if respuesta.derivar else respuesta

    def _filtrar(self, estado: EstadoChat, texto: str) -> tuple[EstadoChat, tuple[MensajeBot, ...]]:
        """Avisa una sola vez y sigue: la consulta queda etiquetada, nunca se descarta."""
        if estado.alcance or estado.linea == _LINEA_SIN_FILTRO or not _NO_SE_TOMA.search(texto):
            return estado, ()
        return estado.con(alcance=FUERA_DE_ALCANCE), (MensajeBot(self._conocimiento.aviso_fuera_de_alcance()),)

    def _ubicar(self, estado: EstadoChat, texto: str) -> tuple[EstadoChat, tuple[MensajeBot, ...]]:
        """Si el lugar queda lejos se avisa enseguida, sin cortar la consulta."""
        if estado.paso not in (Paso.INICIO, Paso.LOCALIDAD):
            return estado, ()
        al_empezar = estado.paso is Paso.INICIO
        lejano = self._cobertura.lejano_en(texto, en_una_frase=al_empezar)
        if not lejano:
            return estado, ()
        aviso = (MensajeBot(self._conocimiento.aviso_fuera_de_zona()),)
        return (estado.con(localidad=lejano) if al_empezar else estado), aviso

    def _con_faq(self, estado: EstadoChat, texto: str, contexto: ContextoChat) -> Respuesta | None:
        if contexto.con_adjunto or not self._es_pregunta(estado, texto):
            return None
        conocida = self._conocimiento.responder_pregunta(texto)
        if conocida is None:
            return None
        ids = [i for i in estado.faqs.split(",") if i]
        # Contestarla es entender el mensaje: no cuenta como intento fallido.
        nuevo = estado.con(ilegible="", faqs=",".join(dict.fromkeys([*ids, conocida.id])))
        contestacion = MensajeBot(conocida.texto)
        if estado.paso is Paso.INICIO:
            saludo = self._guiado.responder(nuevo, texto, contexto)
            return replace(saludo, mensajes=(contestacion, *saludo.mensajes))
        if estado.paso is Paso.DESCRIPCION:
            # Acá una pregunta también es la descripción de lo que necesita: se contesta y se deriva.
            cierre = self._guiado.responder(nuevo, texto, contexto)
            return replace(cierre, mensajes=(contestacion, *cierre.mensajes))
        return Respuesta(nuevo, (contestacion, pregunta_pendiente(estado.paso)))

    def _sin_respuesta(self, estado: EstadoChat, texto: str, contexto: ContextoChat) -> Respuesta | None:
        """Una pregunta que no sabe contestar no es un nombre ni una localidad: la ve una persona."""
        if contexto.con_adjunto or estado.paso not in _PASOS_DE_DATOS or "?" not in texto:
            return None
        return self._guiado.responder(
            estado.con(descripcion="\n".join(filter(None, (estado.descripcion, texto)))), "persona", contexto
        )

    @staticmethod
    def _es_pregunta(estado: EstadoChat, texto: str) -> bool:
        if estado.paso is Paso.LISTO or PIDE_PERSONA.search(texto) or not _ES_PREGUNTA.search(texto):
            return False
        if estado.paso is Paso.CONTACTO and es_contacto(texto):
            return False
        return not (estado.paso is Paso.LINEA and elige_linea(texto))
