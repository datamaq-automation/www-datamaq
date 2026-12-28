"""src/adapters/chat/gateways/responder_por_reglas.py — Flujo guiado de atención: reglas y botones, sin IA."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re
from dataclasses import replace

from src.adapters.chat.gateways.negativas import no_deja_datos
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
from src.domain.leads.value_objects import telefono_en

PIDE_PERSONA = re.compile(r"\b(humano|persona|agente|asesor|operador)\b", re.IGNORECASE)
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_SIN_EMPRESA = {"-", "no", "ninguna", "particular", "no tengo", "n/a"}
_CONTACTO_ILEGIBLE = "No pude leer ese dato. Pasame un teléfono con característica o un email."
_PREGUNTA_CONTACTO = "¿A qué teléfono o email te contactamos? Así te podemos responder aunque se corte el chat."
_PREGUNTA_LOCALIDAD = "¿En qué localidad está la planta o el lugar?"
_PREGUNTA_NOMBRE = "¿Cómo te llamás?"
_PREGUNTA_EMPRESA = "¿De qué empresa o planta nos escribís? (si es particular, escribí «no»)"
_PREGUNTA_DESCRIPCION = "Contanos en pocas palabras qué necesitás resolver."
_PREGUNTAS = {
    Paso.CONTACTO: _PREGUNTA_CONTACTO,
    Paso.LOCALIDAD: _PREGUNTA_LOCALIDAD,
    Paso.NOMBRE: _PREGUNTA_NOMBRE,
    Paso.EMPRESA: _PREGUNTA_EMPRESA,
    Paso.DESCRIPCION: _PREGUNTA_DESCRIPCION,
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


def _email_en(texto: str) -> str:
    """Sin la casilla de DataMaq, que se nombra al preguntar por ella, salvo que sea todo el mensaje."""
    encontrados: list[str] = _EMAIL_EN_TEXTO.findall(texto)
    propios = "" if _EMAIL.match(texto.strip()) else _CASILLA_PROPIA
    return next((e for e in encontrados if not propios or not e.lower().endswith(propios)), "")


def _con_telefono(texto: str) -> bool:
    return len(re.sub(r"\D", "", texto)) >= 8


def es_contacto(texto: str) -> bool:
    """También si el email viene dentro de una frase: «mi mail es ana@example.com»."""
    return bool(_EMAIL.match(texto) or _email_en(texto)) or _con_telefono(texto)


def _elegida(texto: str, opciones: tuple[Opcion, ...]) -> Opcion | None:
    limpio = texto.strip().lower()
    if limpio.isdigit() and 1 <= int(limpio) <= len(opciones):
        return opciones[int(limpio) - 1]
    return next((o for o in opciones if limpio in (o.valor.lower(), o.titulo.lower())), None)


def _consulta_en(texto: str) -> str:
    """El primer mensaje suele ser la consulta. Vacío si es solo un saludo o es muy corto."""
    return texto if len(_SALUDO.sub("", texto)) >= _CONSULTA_MINIMA else ""


def contacto_en(texto: str) -> str:
    """El email o el teléfono con característica que venga dentro de un mensaje. Vacío si no hay."""
    email = _email_en(texto)
    if email:
        return email
    for posible in _TELEFONO_EN_TEXTO.finditer(texto):
        numero = posible[0].strip()
        if 10 <= len(re.sub(r"\D", "", numero)) <= 13 and not _CUIT.fullmatch(numero):
            return numero
    return ""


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


def _telefono_sin_dudas(texto: str) -> str:
    numero = telefono_en(texto)
    return "" if _ROTULA_OTRO_NUMERO.search(texto[: texto.find(numero)]) else numero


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
        descripcion=estado.consulta or "Consulta por chat",
    )


def _con_lo_conocido(estado: EstadoChat, contexto: ContextoChat) -> EstadoChat:
    """Suma el servicio y la localidad que trae la página."""
    conocida = contexto.linea_conocida if any(o.valor == contexto.linea_conocida for o in LINEAS) else ""
    return estado.con(linea=estado.linea or conocida, localidad=estado.localidad or contexto.localidad_conocida)


def _al_volver(estado: EstadoChat, texto: str, contexto: ContextoChat) -> EstadoChat:
    """Volvió a escribir sin haber dejado contacto: si ahora lo deja, se registra con lo que cuenta."""
    contacto = "" if estado.contacto else contacto_sin_robot(texto)
    if not contacto or _ROTULA_OTRO_NUMERO.search(texto[: texto.find(contacto)]):
        return estado
    con_dato = estado.con(contacto=contacto)
    if texto != contacto:
        con_dato = con_dato.con(aclaracion=_sumar(estado.aclaracion, texto))
    return _con_lo_conocido(con_dato, contexto)


def _se_niega(estado: EstadoChat, texto: str, contexto: ContextoChat) -> bool:
    """A dejar un contacto, cuando ya se lo habían pedido."""
    return estado.paso is Paso.CONTACTO and contexto.vio_la_pregunta and no_deja_datos(texto)


class ResponderPorReglas(ResponderGateway):
    """Adaptador de reglas del puerto `ResponderGateway`. Con `correo`, el cierre lo ofrece."""

    def __init__(self, correo: str = "") -> None:
        self._correo = correo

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
            respuesta = self._derivar(_al_volver(estado, texto, contexto), "Te paso con una persona del equipo.")
        elif texto or estado.paso is Paso.INICIO:
            respuesta = self._por_texto(estado, texto, contexto)
        elif estado.paso is Paso.LINEA:
            respuesta = Respuesta(estado.con(ilegible=""), (_pregunta_linea(),))
        else:
            respuesta = Respuesta(estado.con(ilegible=""), (MensajeBot(_PREGUNTAS[estado.paso]),))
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
        if PIDE_PERSONA.search(texto) or _se_niega(estado, texto, contexto):
            return self._derivar(estado, "Te paso con una persona del equipo.")
        if estado.paso is Paso.CONTACTO:
            return self._repreguntar(estado, MensajeBot(_CONTACTO_ILEGIBLE))
        if estado.paso is Paso.DESCRIPCION:
            return self._descripcion(estado, texto)
        if estado.paso is Paso.LISTO:
            # Volvió a escribir después del cierre: el robot no tiene más preguntas y callarse la dejaría sin atender.
            return self._derivar(_al_volver(estado, texto, contexto), "Te paso con una persona del equipo.")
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
        if estado.descripcion:
            # Ya contó qué necesita en el primer mensaje: no se le pregunta de nuevo.
            return self._derivar(estado.con(empresa=empresa), "¡Gracias! Ya tengo todo.")
        return Respuesta(
            estado.con(paso=Paso.DESCRIPCION, empresa=empresa),
            (MensajeBot(_PREGUNTA_DESCRIPCION),),
        )

    def _con_contacto(self, estado: EstadoChat, texto: str, contexto: ContextoChat) -> Respuesta:
        """De una frase se guarda el email o el teléfono, y la frase va a la consulta. Un teléfono que admite otra
        lectura («11 5555-1234 de 9 a 17») queda con su frase: recortarla podría cambiarlo."""
        email = _email_en(texto)
        dato = email or _telefono_sin_dudas(texto)
        resto = texto.replace(dato, "", 1).strip(" .,;:")
        if not dato or not resto:
            return self._contacto(estado, dato or texto, contexto)
        estado = estado.con(aclaracion=_sumar(estado.aclaracion, texto))
        if email and PIDE_PERSONA.search(resto):
            conocido = _con_lo_conocido(estado.con(contacto=email), contexto)
            return self._derivar(conocido, "Te paso con una persona del equipo.")
        return self._contacto(estado, dato, contexto)

    def _contacto(self, estado: EstadoChat, texto: str, contexto: ContextoChat) -> Respuesta:
        """Con el contacto ya se registra el lead: quien cierre el chat después no se pierde."""
        nuevo = _con_lo_conocido(estado.con(contacto=texto), contexto)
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
            if _consulta_en(texto):
                # En vez de elegir, contó el problema: es la consulta, y de ahí sale la prioridad.
                estado = estado.con(aclaracion=_sumar(estado.aclaracion, texto))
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
        if self._correo:
            cierre += f"\nTambién podés escribirnos por correo a {self._correo}."
        lead = _solicitud(estado) if estado.contacto else None
        return Respuesta(estado.con(paso=Paso.LISTO), (MensajeBot(cierre),), derivar=True, lead=lead)
