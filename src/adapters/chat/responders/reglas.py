"""src/adapters/chat/responders/reglas.py — Flujo guiado de atención: reglas y botones, sin IA."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re

from src.domain.chat.entities import (
    LINEAS,
    ContextoChat,
    EstadoChat,
    MensajeBot,
    Opcion,
    Paso,
    Respuesta,
    SolicitudLead,
    titulo_de_linea,
)
from src.domain.chat.ports import ResponderMensaje

_PIDE_PERSONA = re.compile(r"\b(humano|persona|agente|asesor|operador)\b", re.IGNORECASE)
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_SIN_EMPRESA = {"-", "no", "ninguna", "particular", "no tengo", "n/a"}


def _contacto_valido(texto: str) -> bool:
    return bool(_EMAIL.match(texto)) or len(re.sub(r"\D", "", texto)) >= 8


def _elegida(texto: str, opciones: tuple[Opcion, ...]) -> Opcion | None:
    limpio = texto.strip().lower()
    if limpio.isdigit() and 1 <= int(limpio) <= len(opciones):
        return opciones[int(limpio) - 1]
    return next((o for o in opciones if limpio in (o.valor.lower(), o.titulo.lower())), None)


def _pregunta_linea(prefijo: str = "") -> MensajeBot:
    return MensajeBot(f"{prefijo}¿Sobre qué servicio es tu consulta?", LINEAS)


class ResponderPorReglas(ResponderMensaje):
    """Adaptador de reglas del puerto `ResponderMensaje`."""

    def responder(self, estado: EstadoChat, entrada: str, contexto: ContextoChat) -> Respuesta:
        texto = entrada.strip()
        if estado.paso is Paso.INICIO:
            saludo = "¡Hola! Soy el asistente de DataMaq. Te hago unas preguntas para que un técnico te responda con todo claro. "
            return Respuesta(estado.con(paso=Paso.LINEA), (_pregunta_linea(saludo),))
        if estado.paso is Paso.LINEA:
            return self._linea(estado, texto, contexto)
        if _PIDE_PERSONA.search(texto):
            return self._derivar(estado, contexto, "Te paso con una persona del equipo.")
        if estado.paso is Paso.LOCALIDAD:
            return self._dato(estado, texto, "localidad", Paso.NOMBRE, "¿Cómo te llamás?", 2)
        if estado.paso is Paso.NOMBRE:
            return self._dato(
                estado,
                texto,
                "nombre",
                Paso.EMPRESA,
                "¿De qué empresa o planta nos escribís? (si es particular, escribí «no»)",
                2,
            )
        if estado.paso is Paso.EMPRESA:
            empresa = "" if texto.lower() in _SIN_EMPRESA else texto
            return Respuesta(
                estado.con(paso=Paso.CONTACTO, empresa=empresa),
                (MensajeBot("¿A qué teléfono o email te contactamos?"),),
            )
        if estado.paso is Paso.CONTACTO:
            return self._contacto(estado, texto)
        if estado.paso is Paso.DESCRIPCION:
            return self._descripcion(estado, texto, contexto)
        return Respuesta(estado)

    def _contacto(self, estado: EstadoChat, texto: str) -> Respuesta:
        if not _contacto_valido(texto):
            return Respuesta(
                estado, (MensajeBot("No pude leer ese dato. Pasame un teléfono con característica o un email."),)
            )
        return Respuesta(
            estado.con(paso=Paso.DESCRIPCION, contacto=texto),
            (MensajeBot("Contanos en pocas palabras qué necesitás resolver."),),
        )

    def _descripcion(self, estado: EstadoChat, texto: str, contexto: ContextoChat) -> Respuesta:
        if len(texto) < 5:
            return Respuesta(
                estado, (MensajeBot("Escribí una breve descripción del problema, así el técnico llega preparado."),)
            )
        return self._derivar(estado.con(descripcion=texto), contexto, "¡Gracias! Ya tengo todo.")

    def _linea(self, estado: EstadoChat, texto: str, contexto: ContextoChat) -> Respuesta:
        if _PIDE_PERSONA.search(texto) and _elegida(texto, LINEAS) is None:
            return self._derivar(estado, contexto, "Te paso con una persona del equipo.")
        opcion = _elegida(texto, LINEAS)
        if opcion is None:
            return Respuesta(estado, (_pregunta_linea("No te entendí. "),))
        localidad = estado.localidad or contexto.localidad_conocida
        nuevo = estado.con(linea=opcion.valor, localidad=localidad)
        if localidad:
            return Respuesta(nuevo.con(paso=Paso.NOMBRE), (MensajeBot("Perfecto. ¿Cómo te llamás?"),))
        return Respuesta(
            nuevo.con(paso=Paso.LOCALIDAD), (MensajeBot("Perfecto. ¿En qué localidad está la planta o el lugar?"),)
        )

    def _dato(
        self, estado: EstadoChat, texto: str, campo: str, siguiente: Paso, pregunta: str, minimo: int
    ) -> Respuesta:
        if len(texto) < minimo:
            return Respuesta(estado, (MensajeBot("Necesito un dato un poco más completo. ¿Me lo repetís?"),))
        return Respuesta(estado.con(paso=siguiente, **{campo: texto}), (MensajeBot(pregunta),))

    def _derivar(self, estado: EstadoChat, contexto: ContextoChat, apertura: str) -> Respuesta:
        cierre = f"{apertura} Un técnico de DataMaq te responde {contexto.cuando_responden}."
        lead = None
        if estado.contacto and estado.nombre:
            lead = SolicitudLead(
                nombre=estado.nombre,
                empresa=estado.empresa,
                contacto=estado.contacto,
                linea=titulo_de_linea(estado.linea) if estado.linea else "",
                localidad=estado.localidad,
                descripcion=estado.descripcion or "Consulta por chat",
            )
        return Respuesta(estado.con(paso=Paso.LISTO), (MensajeBot(cierre),), derivar=True, lead=lead)
