"""src/adapters/chat/gateways/responder_por_reglas.py — Flujo guiado de atención: reglas y botones, sin IA."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re
from dataclasses import replace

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
from src.domain.chat.ports import ResponderGateway

PIDE_PERSONA = re.compile(r"\b(humano|persona|agente|asesor|operador)\b", re.IGNORECASE)
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_SIN_EMPRESA = {"-", "no", "ninguna", "particular", "no tengo", "n/a"}
_CONTACTO_ILEGIBLE = "No pude leer ese dato. Pasame un teléfono con característica o un email."
_PREGUNTA_CONTACTO = "¿A qué teléfono o email te contactamos? Así te podemos responder aunque se corte el chat."
_PREGUNTA_LOCALIDAD = "¿En qué localidad está la planta o el lugar?"
_PREGUNTA_NOMBRE = "¿Cómo te llamás?"
_PREGUNTA_EMPRESA = "¿De qué empresa o planta nos escribís? (si es particular, escribí «no»)"
_PREGUNTAS = {
    Paso.CONTACTO: _PREGUNTA_CONTACTO,
    Paso.LOCALIDAD: _PREGUNTA_LOCALIDAD,
    Paso.NOMBRE: _PREGUNTA_NOMBRE,
    Paso.EMPRESA: _PREGUNTA_EMPRESA,
}
# Plazo que el dueño se comprometió a cumplir (2026-12-23): el mismo a cualquier hora.
PLAZO_DE_RESPUESTA = "dentro de un día hábil"
_ACUSE_ARCHIVO = MensajeBot("Recibí el archivo, lo ve el técnico junto con tu consulta.")
_SOLO_ARCHIVO = "Envió un archivo"
_SALUDO = re.compile(
    r"^(?:[\s,.!¡¿?]*(?:hola|buen[oa]?s?|d[ií]as?|tardes|noches|qu[eé] tal|c[oó]mo (?:est[aá]s?|est[aá]n|and[aá]s?|va)))+[\s,.!?]*",
    re.IGNORECASE,
)
_EMAIL_EN_TEXTO = re.compile(r"\w[^@\s<>(),;:\"«»“”*\[\]/\\]*@[^@\s<>(),;:\"«»“”*\[\]/\\]+\.[a-z]{2,}", re.IGNORECASE)
_CASILLA_PROPIA = "@datamaq.com.ar"
_CUIT = re.compile(r"\b\d{2}-?\d{8}-?\d\b")
_TELEFONO_EN_TEXTO = re.compile(r"\+?\(?\d[\d\s().-]{7,}\d")
_CONSULTA_MINIMA = 12
_PEDIDO_CORTO = 60
_HORARIO_PEGADO = re.compile(r"[\s.-]+\d{1,2}(?:[.-]\d{1,2})?$")
_SIGUE_UN_HORARIO = re.compile(
    r"\s*(?:a\s+\d|a\.?m\b|p\.?m\b|h(?:s|oras?)?\b|:\d\d|de la (?:ma[ñn]ana|tarde|noche))", re.IGNORECASE
)
"""«11 5555 1234 8 a 17 hs»: el 8 no es del teléfono."""
_RELLENO = re.compile(
    r"\b(?:mis?|e-?mail|mail|correo|n[uú]mero|tel(?:[eé]fono)?|cel(?:ular)?|whats\w*|wsp|es|son|el|la|al|a|o|y|de|por|favor"
    r"|gracias|escrib\w+|ll[aá]m\w+|contact\w+|me|pod[eé]s|pueden)\b|[\W_]",
    re.IGNORECASE,
)
_HORARIO = re.compile(
    r"despu[eé]s|antes|desde|hasta|entre|las|horas?|hs|lunes|martes|mi[eé]rcoles|jueves|viernes|ma[ñn]ana|tarde|noche|\d",
    re.IGNORECASE,
)
_CONSULTA_SIN_RELLENO = 8


def es_contacto(texto: str) -> bool:
    """También si viene dentro de una frase: «mi mail es ana@example.com»."""
    con_email = _EMAIL.match(texto) or _emails(texto)
    return bool(con_email) or len(re.sub(r"\D", "", _sin_otros_numeros(texto))) >= 8


def _elegida(texto: str, opciones: tuple[Opcion, ...]) -> Opcion | None:
    limpio = texto.strip().lower()
    if limpio.isdigit() and 1 <= int(limpio) <= len(opciones):
        return opciones[int(limpio) - 1]
    return next((o for o in opciones if limpio in (o.valor.lower(), o.titulo.lower())), None)


def _consulta_en(texto: str) -> str:
    """El primer mensaje suele ser la consulta. Vacío si es solo un saludo o es muy corto."""
    return texto if len(_SALUDO.sub("", texto)) >= _CONSULTA_MINIMA else ""


def _emails(texto: str) -> list[str]:
    """Sin la casilla de DataMaq, que se nombra al preguntar por ella, salvo que sea todo el mensaje."""
    limpio = texto.strip()
    encontrados = _EMAIL_EN_TEXTO.findall(texto)
    return [e for e in encontrados if e == limpio or not e.lower().endswith(_CASILLA_PROPIA)]


def _sin_otros_numeros(texto: str) -> str:
    """Quita el DNI, el medidor o la factura que la persona nombró como tales."""
    return _NUMERO.sub(lambda n: "" if _ROTULA_OTRO_NUMERO.search(texto[: n.start()]) else n[0], texto)


def _telefono_completo(posible: re.Match[str]) -> str:
    numero = posible[0].strip()
    if not _SIGUE_UN_HORARIO.match(posible.string, posible.end()):
        return numero
    recortado = _HORARIO_PEGADO.sub("", numero)
    return recortado if len(re.sub(r"\D", "", recortado)) >= 10 else numero


def contacto_en(texto: str) -> str:
    """El email o el teléfono con característica que venga dentro de un mensaje. Vacío si no hay."""
    emails = _emails(texto)
    if emails:
        return emails[0]
    for posible in _TELEFONO_EN_TEXTO.finditer(_sin_otros_numeros(texto)):
        numero = _telefono_completo(posible)
        if 10 <= len(re.sub(r"\D", "", numero)) <= 13 and not _CUIT.fullmatch(numero):
            return numero
    return ""


def _resto(texto: str, contacto: str) -> str:
    """Lo que el mensaje dice además del contacto. Vacío si solo lo presenta: «mi mail es…»."""
    return _RELLENO.sub("", texto.replace(contacto, "", 1))


def _conto_que_necesita(descripcion: str) -> bool:
    """Un horario u otro contacto suman a la consulta, pero no la reemplazan."""
    sin_contactos = _EMAIL_EN_TEXTO.sub("", descripcion)
    return len(_HORARIO.sub("", _RELLENO.sub("", sin_contactos))) >= _CONSULTA_SIN_RELLENO


_NOMBRA_UN_TELEFONO = re.compile(
    r"\b(?:tel(?:s|[eé]f\w*)?|cel(?:s|u|ular(?:es)?)?|whats\w*|wsp|wpp"
    r"|(?<!se )ll[aá]m(?!o\b|amos\b|ativ)\w*)\b",  # «me llamo» y «se llama» no piden un llamado.
    re.IGNORECASE,
)
_ROTULA_OTRO_NUMERO = re.compile(
    r"\b(?:dni|cui[tl]|medidor|serie|factura|suministro|nis|(?:n[uú]mero|nro\.?|n[°º]) de cliente)\b"
    r"(?:\W|\b(?:es|el|n[oº]?|nro|n[uú]mero)\b)*$",
    re.IGNORECASE,
)
"""«mi DNI es 12.345.678», pero no «por la factura al 42551234»."""
_CERCA = 45
"""Hasta dónde se busca el número después de «llamame» o «tel»."""
_NUMERO = re.compile(r"\d[\d\s.-]{6,}\d")
_FECHA = re.compile(
    r"(?:0?[1-9]|[12]\d|3[01])([-./ ])(?:0?[1-9]|1[0-2])\1(?:(?:19|20)\d\d|\d\d)"
    r"|(?:19|20)\d\d([-./ ])(?:0?[1-9]|1[0-2])\2(?:0?[1-9]|[12]\d|3[01])"
)
_DNI = re.compile(r"\d{1,3}(\.\d{3})+")
_TELEFONO_LOCAL = re.compile(r"(?<![\d-])(?!(?:19|20)\d\d-(?:19|20)\d\d)\d{4}-\d{4}(?![\d-])")


def _puede_ser_telefono(numero: str) -> bool:
    es_otra_cosa = _CUIT.fullmatch(numero) or _FECHA.fullmatch(numero)
    return not es_otra_cosa and 8 <= len(re.sub(r"\D", "", numero)) <= 13


def _telefono_nombrado(texto: str) -> str:
    for palabra in _NOMBRA_UN_TELEFONO.finditer(texto):
        for numero in _NUMERO.finditer(texto, palabra.end()):
            entre = texto[palabra.end() : numero.start()]
            if len(entre) <= _CERCA and not _ROTULA_OTRO_NUMERO.search(entre) and _puede_ser_telefono(numero[0]):
                return numero[0]
    return ""


def contacto_sin_robot(texto: str) -> str:
    """Con el CRM caído no se puede repreguntar: también vale un número sin característica, si parece un teléfono."""
    encontrado = contacto_en(texto) or _telefono_nombrado(texto)
    if encontrado:
        return encontrado
    local = _TELEFONO_LOCAL.search(texto)
    if local:
        return local[0]
    limpio = texto.strip()
    suelto = re.fullmatch(r"[\d\s()+.-]+", limpio) and _puede_ser_telefono(limpio) and not _DNI.fullmatch(limpio)
    return limpio if suelto else ""


def _sumar(descripcion: str, texto: str) -> str:
    return f"{descripcion}\n{texto}" if descripcion else texto


def telefono_legible(numero: str) -> str:
    """`541156297160` → `+54 11 5629-7160`; otro formato queda en dígitos."""
    partes = re.fullmatch(r"54(11)(\d{4})(\d{4})", numero)
    return f"+54 {partes[1]} {partes[2]}-{partes[3]}" if partes else f"+{numero}"


def elige_linea(texto: str) -> bool:
    return _elegida(texto, LINEAS) is not None


def saluda_ahora(estado: EstadoChat, contexto: ContextoChat) -> bool:
    """La respuesta a este mensaje empieza con el saludo."""
    return estado.paso is Paso.INICIO and not contexto.ya_saludo


def pregunta_pendiente(paso: Paso) -> MensajeBot:
    """La pregunta que el visitante todavía no contestó en ese paso."""
    return _pregunta_linea() if paso is Paso.LINEA else MensajeBot(_PREGUNTAS[paso])


def _pregunta_linea(prefijo: str = "") -> MensajeBot:
    return MensajeBot(f"{prefijo}¿Sobre qué servicio es tu consulta?", LINEAS)


def _solicitud(estado: EstadoChat) -> SolicitudLead:
    return SolicitudLead(
        nombre=estado.nombre,
        empresa=estado.empresa,
        contacto=estado.contacto,
        linea=titulo_de_linea(estado.linea) if estado.linea else "",
        localidad=estado.localidad,
        descripcion=estado.descripcion or "Consulta por chat",
    )


class ResponderPorReglas(ResponderGateway):
    """Adaptador de reglas del puerto `ResponderGateway`. Con `whatsapp`, el cierre ofrece seguir por ahí."""

    def __init__(self, whatsapp: str = "") -> None:
        self._whatsapp = whatsapp

    def responder(self, estado: EstadoChat, entrada: str, contexto: ContextoChat) -> Respuesta:
        texto = entrada.strip()
        responder = self._con_archivo if contexto.con_adjunto else self._por_texto
        respuesta = responder(estado, texto, contexto)
        if respuesta.estado.paso is estado.paso:
            return respuesta
        return replace(respuesta, estado=respuesta.estado.con(ilegible=""))

    def _con_archivo(self, estado: EstadoChat, texto: str, contexto: ContextoChat) -> Respuesta:
        """Se acusa recibo siempre; sin texto, además se pide lo que falta, para que no quede sin respuesta."""
        if estado.paso is Paso.DESCRIPCION and len(texto) < 5:
            respuesta = self._derivar(estado.con(descripcion=_SOLO_ARCHIVO), "¡Gracias! Ya tengo todo.")
        elif estado.paso is Paso.LISTO:
            respuesta = self._derivar(estado, "Te paso con una persona del equipo.")
        elif texto or estado.paso is Paso.INICIO:
            respuesta = self._por_texto(estado, texto, contexto)
        elif estado.paso is Paso.LINEA:
            respuesta = Respuesta(estado, (_pregunta_linea(),))
        else:
            respuesta = Respuesta(estado, (MensajeBot(_PREGUNTAS[estado.paso]),))
        # Al empezar, primero el saludo.
        mensajes = list(respuesta.mensajes)
        mensajes.insert(1 if saluda_ahora(estado, contexto) else 0, _ACUSE_ARCHIVO)
        return replace(respuesta, mensajes=tuple(mensajes))

    def _por_texto(self, estado: EstadoChat, texto: str, contexto: ContextoChat) -> Respuesta:
        if estado.paso is Paso.INICIO:
            return self._inicio(estado, texto, contexto)
        if estado.paso is Paso.CONTACTO and es_contacto(texto):
            return self._con_contacto(estado, texto, contexto)
        if estado.paso is Paso.LINEA:
            return self._linea(estado, texto, contexto)
        if PIDE_PERSONA.search(texto):
            return self._derivar(estado, "Te paso con una persona del equipo.")
        if estado.paso is Paso.CONTACTO:
            return self._repreguntar(estado, MensajeBot(_CONTACTO_ILEGIBLE))
        if estado.paso is Paso.DESCRIPCION:
            return self._descripcion(estado, texto)
        if estado.paso is Paso.LISTO:
            # Volvió a escribir después del cierre: el robot no tiene más preguntas y callarse la dejaría sin atender.
            contacto = estado.contacto or contacto_en(texto)
            return self._derivar(estado.con(contacto=contacto), "Te paso con una persona del equipo.")
        return self._ficha(estado, texto)

    def _inicio(self, estado: EstadoChat, texto: str, contexto: ContextoChat) -> Respuesta:
        contacto = contacto_en(texto) if contexto.ya_saludo else ""
        descripcion = texto if _consulta_en(texto.replace(contacto, "")) else ""
        con_consulta = estado.con(paso=Paso.CONTACTO, descripcion=descripcion)
        if not contexto.ya_saludo:
            saludo = "¡Hola! Soy el asistente de DataMaq. Te hago unas preguntas para que un técnico te responda con todo claro. "
            return Respuesta(con_consulta, (MensajeBot(saludo + _PREGUNTA_CONTACTO),))
        if contacto:
            return self._contacto(con_consulta, contacto, contexto)
        opcion = _elegida(texto, LINEAS)
        if opcion is not None:
            elegida = estado.con(paso=Paso.CONTACTO, linea=opcion.valor)
            return Respuesta(elegida, (MensajeBot(f"Perfecto. {_PREGUNTA_CONTACTO}"),))
        if len(texto) <= _PEDIDO_CORTO and PIDE_PERSONA.search(texto):
            return self._derivar(estado, "Te paso con una persona del equipo.")
        if not con_consulta.descripcion:
            return Respuesta(estado, (MensajeBot("Contame qué necesitás resolver, o elegí una opción.", LINEAS),))
        return Respuesta(con_consulta, (MensajeBot(f"Gracias por contarme. {_PREGUNTA_CONTACTO}"),))

    def _ficha(self, estado: EstadoChat, texto: str) -> Respuesta:
        """Localidad, nombre y empresa."""
        if estado.paso is Paso.LOCALIDAD:
            return self._dato(estado, texto, "localidad", Paso.NOMBRE, _PREGUNTA_NOMBRE, 2)
        if estado.paso is Paso.NOMBRE:
            return self._dato(estado, texto, "nombre", Paso.EMPRESA, _PREGUNTA_EMPRESA, 2)
        if estado.paso is Paso.EMPRESA:
            return self._empresa(estado, texto)
        return Respuesta(estado)

    def _empresa(self, estado: EstadoChat, texto: str) -> Respuesta:
        empresa = "" if texto.lower() in _SIN_EMPRESA else texto
        if _conto_que_necesita(estado.descripcion):
            # Ya contó qué necesita en el primer mensaje: no se le pregunta de nuevo.
            return self._derivar(estado.con(empresa=empresa), "¡Gracias! Ya tengo todo.")
        return Respuesta(
            estado.con(paso=Paso.DESCRIPCION, empresa=empresa),
            (MensajeBot("Contanos en pocas palabras qué necesitás resolver."),),
        )

    def _con_contacto(self, estado: EstadoChat, texto: str, contexto: ContextoChat) -> Respuesta:
        """Guarda solo el dato; si el mensaje dice algo más, va entero a la consulta."""
        contacto = contacto_en(texto) or texto
        if _resto(texto, contacto):
            estado = estado.con(descripcion=_sumar(estado.descripcion, texto))
        if PIDE_PERSONA.search(texto.replace(contacto, "", 1)):
            return self._derivar(estado.con(contacto=contacto), "Te paso con una persona del equipo.")
        return self._contacto(estado, contacto, contexto)

    def _contacto(self, estado: EstadoChat, texto: str, contexto: ContextoChat) -> Respuesta:
        """Con el contacto ya se registra el lead: quien cierre el chat después no se pierde."""
        conocida = contexto.linea_conocida if any(o.valor == contexto.linea_conocida for o in LINEAS) else ""
        nuevo = estado.con(
            contacto=texto,
            linea=estado.linea or conocida,
            localidad=estado.localidad or contexto.localidad_conocida,
        )
        if not nuevo.linea:
            return Respuesta(nuevo.con(paso=Paso.LINEA), (_pregunta_linea("¡Gracias! "),), lead=_solicitud(nuevo))
        siguiente = self._despues_de_linea(nuevo, "¡Gracias!")
        return Respuesta(siguiente.estado, siguiente.mensajes, lead=_solicitud(nuevo))

    def _despues_de_linea(self, estado: EstadoChat, apertura: str) -> Respuesta:
        if estado.localidad:
            return Respuesta(estado.con(paso=Paso.NOMBRE), (MensajeBot(f"{apertura} {_PREGUNTA_NOMBRE}"),))
        return Respuesta(estado.con(paso=Paso.LOCALIDAD), (MensajeBot(f"{apertura} {_PREGUNTA_LOCALIDAD}"),))

    def _descripcion(self, estado: EstadoChat, texto: str) -> Respuesta:
        if len(texto) < 5:
            return self._repreguntar(
                estado, MensajeBot("Escribí una breve descripción del problema, así el técnico llega preparado.")
            )
        completa = _sumar(estado.descripcion, texto)
        return self._derivar(estado.con(descripcion=completa), "¡Gracias! Ya tengo todo.")

    def _linea(self, estado: EstadoChat, texto: str, contexto: ContextoChat) -> Respuesta:
        if PIDE_PERSONA.search(texto) and _elegida(texto, LINEAS) is None:
            return self._derivar(estado, "Te paso con una persona del equipo.")
        opcion = _elegida(texto, LINEAS)
        if opcion is None:
            return self._repreguntar(estado, _pregunta_linea("No te entendí. "))
        localidad = estado.localidad or contexto.localidad_conocida
        return self._despues_de_linea(estado.con(linea=opcion.valor, localidad=localidad), "Perfecto.")

    def _dato(
        self, estado: EstadoChat, texto: str, campo: str, siguiente: Paso, pregunta: str, minimo: int
    ) -> Respuesta:
        if len(texto) < minimo:
            return self._repreguntar(estado, MensajeBot("Necesito un dato un poco más completo. ¿Me lo repetís?"))
        return Respuesta(estado.con(paso=siguiente, **{campo: texto}), (MensajeBot(pregunta),))

    def _repreguntar(self, estado: EstadoChat, mensaje: MensajeBot) -> Respuesta:
        """Una sola vez por dato: a la segunda respuesta que no se entiende, sigue una persona."""
        if estado.ilegible:
            return self._derivar(estado, "Te paso con una persona del equipo.")
        return Respuesta(estado.con(ilegible="si"), (mensaje,))

    def _derivar(self, estado: EstadoChat, apertura: str) -> Respuesta:
        cierre = f"{apertura} Un técnico de DataMaq te responde {PLAZO_DE_RESPUESTA}."
        if self._whatsapp:
            cierre += (
                f"\nSi es urgente, escribinos por WhatsApp al {telefono_legible(self._whatsapp)}: "
                f"https://wa.me/{self._whatsapp}"
            )
        lead = _solicitud(estado) if estado.contacto else None
        return Respuesta(estado.con(paso=Paso.LISTO), (MensajeBot(cierre),), derivar=True, lead=lead)
