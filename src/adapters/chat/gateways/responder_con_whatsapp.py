"""src/adapters/chat/gateways/responder_con_whatsapp.py — Da el WhatsApp a quien lo pide, sin perder la conversación."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re
from dataclasses import replace

from src.adapters.chat.gateways.responder_por_reglas import (
    PIDE_PERSONA,
    contacto_sin_robot,
    es_contacto,
    pregunta_pendiente,
    telefono_legible,
)
from src.domain.chat.entities import ContextoChat, EstadoChat, MensajeBot, Paso, Respuesta
from src.domain.chat.ports import ResponderGateway

_WHATSAPP = r"(?:whats?\s?app?|whats|w[au]th?s+ap+|w[au]s+ap+|[gw]u?as+ap+|wsp|wsap|wpp)"
# Entre el pedido y la palabra solo puede haber relleno: «¿tienen alertas por WhatsApp?» habla de un servicio.
_PALABRA_DE_RELLENO = (
    r"(?:me|nos|a|al|por|de|en|con|el|la|un|una|alg[uú]n|tu|tus|su|sus|es|vos|ustedes|directo|directamente|mejor"
    r"|n[uú]mero|nro|contacto|tel[eé]fono|celular|datamaq|empresa|alguien|t[eé]cnico)"
)
_RELLENO = rf"(?:{_PALABRA_DE_RELLENO}\W+){{0,8}}"
_PEDIDO = (
    r"(?:p[aá]s[aá](?:me|nos|s|n|r|rme|rnos|r[ií]as?|r[ií]an)?|dej[aá]me|pued[eo]n?s?|pod[eé](?:s|mos)|podr[ií]a[ns]?|d[aá](?:me|nos|rme|s|n|r[ií]as?|r[ií]an)|decime|dec[ií]s"
    r"|mand(?:[aá](?:me|s|r|rme|r[ií]as?|r[ií]an)|o)|env[ií][aá](?:me|s|rme)|compart[ií](?:me|s|rme)|ten[eé]s|tienen|tienes|usan|hay"
    r"|cu[aá]l(?: ser[ií]a)?|qu[eé]|(?<!no )quiero|(?<!no )prefiero|preferir[ií]a|necesito|quer[ií]a|quisiera|me gustar[ií]a"
    r"|habl(?:ar|amos|arte|emos|[aá]s)|chatear|segu(?:ir|imos)|sigamos|escrib(?:ir|irte|irles|o|ime|inos|anme|[ií]s)"
    r"|consultar(?:te|les)?|contact(?:ar|arte|arlos|ame|enme|an|[aá]s)|comunic(?:arme|ate|arnos)|ll[aá]m(?:ame|enme))"
)
_CORTESIA = r"(?:hola|buenas|buen d[ií]a|por favor|porfa|gracias|dale|ok|s[ií]|y|o)"
_SIN_SU_NUMERO = r"(?!(?:\W+(?:al?|el|es|n[uú]mero|nro)){0,3}\W*\d[\d\s().-]{5,}\d)"
"""«escribime por WhatsApp al 11 5555-1234»: deja el suyo."""
_PIDE_WHATSAPP = re.compile(
    rf"\b(?:{_PEDIDO}\W+){{1,4}}{_RELLENO}{_WHATSAPP}\b{_SIN_SU_NUMERO}(?:\W+(?:tienen|ten[eé]s|usan))?"
    rf"|\b{_WHATSAPP}\W+(?:tienen|ten[eé]s|usan|de (?:ustedes|datamaq|la empresa|contacto))\b"
    rf"|^\W*(?:{_CORTESIA}\W+){{0,5}}{_RELLENO}{_WHATSAPP}(?:\W+{_CORTESIA}){{0,5}}\W*$",
    re.IGNORECASE,
)
_SIN_CONTENIDO = re.compile(rf"\b(?:{_CORTESIA}|{_PALABRA_DE_RELLENO})\b|\W+", re.IGNORECASE)
_CONSULTA_MINIMA = 12
_DESCRIPCION_MINIMA = 5
_DATO_MINIMO = 3
"""Letras que quedan al sacar el pedido, para tomarlas como la consulta, la descripción o un dato suelto."""


def pide_whatsapp(texto: str) -> bool:
    """«pasame tu WhatsApp», pero no «mi WhatsApp es 11…» (un contacto) ni «alertas por WhatsApp» (un servicio)."""
    return bool(_PIDE_WHATSAPP.search(texto))


def mensaje_con_whatsapp(numero: str) -> MensajeBot:
    return MensajeBot(f"Podés escribirnos por WhatsApp al {telefono_legible(numero)}: https://wa.me/{numero}")


def _letras_de_mas(texto: str) -> int:
    return len(_SIN_CONTENIDO.sub("", _PIDE_WHATSAPP.sub(" ", texto)))


def _con_lo_que_conto(estado: EstadoChat, texto: str) -> EstadoChat:
    """Lo que haya dicho junto con el pedido llega al equipo, aunque sea corto."""
    if _letras_de_mas(texto) < _DATO_MINIMO:
        return estado
    return estado.con(aclaracion="\n".join(filter(None, (estado.aclaracion, texto.strip()))))


class ResponderConWhatsapp(ResponderGateway):
    """Envuelve al flujo del chat: antepone el número cuando lo piden y deja la conversación donde estaba."""

    def __init__(self, siguiente: ResponderGateway, whatsapp: str) -> None:
        self._siguiente = siguiente
        self._aviso = mensaje_con_whatsapp(whatsapp)

    def responder(self, estado: EstadoChat, entrada: str, contexto: ContextoChat) -> Respuesta:
        if not pide_whatsapp(entrada):
            return self._siguiente.responder(estado, entrada, contexto)
        if self._sigue_el_flujo(estado, entrada, contexto):
            respuesta = self._siguiente.responder(estado, entrada, contexto)
        elif estado.paso is Paso.INICIO:
            # Solo pidió el número: para el flujo es un saludo, no la consulta.
            respuesta = self._siguiente.responder(_con_lo_que_conto(estado, entrada), "hola", contexto)
        else:
            # La pregunta sigue pendiente, y pedir el número no cuenta como respuesta ilegible.
            nuevo = _con_lo_que_conto(estado, entrada).con(ilegible="")
            respuesta = Respuesta(nuevo, (pregunta_pendiente(estado.paso),))
        return replace(respuesta, mensajes=(self._aviso, *respuesta.mensajes))

    @staticmethod
    def _sigue_el_flujo(estado: EstadoChat, texto: str, contexto: ContextoChat) -> bool:
        """El mensaje trae, además del pedido, algo que el flujo sabe usar."""
        if contexto.con_adjunto or estado.paso is Paso.LISTO or PIDE_PERSONA.search(texto):
            return True
        if estado.paso is Paso.CONTACTO:
            return es_contacto(texto)
        if estado.paso is Paso.INICIO:
            return _letras_de_mas(texto) >= _CONSULTA_MINIMA or bool(contacto_sin_robot(texto))
        return estado.paso is Paso.DESCRIPCION and _letras_de_mas(texto) >= _DESCRIPCION_MINIMA
