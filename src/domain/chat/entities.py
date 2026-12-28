"""src/domain/chat/entities.py — Entidades y value objects del bot de atención por chat."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from dataclasses import dataclass, field, replace
from datetime import datetime
from enum import StrEnum


class Paso(StrEnum):
    """Paso del flujo guiado en el que está una conversación."""

    INICIO = "inicio"
    LINEA = "linea"
    LOCALIDAD = "localidad"
    NOMBRE = "nombre"
    EMPRESA = "empresa"
    CONTACTO = "contacto"
    DESCRIPCION = "descripcion"
    LISTO = "listo"


@dataclass(frozen=True)
class Opcion:
    """Opción elegible por el visitante."""

    valor: str
    titulo: str


LINEAS: tuple[Opcion, ...] = (
    Opcion("instalacion_powermeter", "Instalar un medidor Powermeter"),
    Opcion("electronica_industrial", "Electrónica industrial (gráfica y papelera)"),
    Opcion("limpieza_condensadores_aa", "Limpieza de condensadores de A/A"),
    Opcion("control_demanda", "Control de demanda y potencia contratada"),
    Opcion("factor_potencia", "Factor de potencia y multas por reactiva"),
    Opcion("calidad_energia", "Calidad de energía"),
    Opcion("banco_capacitores", "Banco de capacitores"),
    Opcion("otra", "Otra consulta"),
)


@dataclass(frozen=True)
class EstadoChat:
    """Lo que el bot sabe de una conversación. Inmutable: cada respuesta devuelve uno nuevo."""

    paso: Paso = Paso.INICIO
    linea: str = ""
    localidad: str = ""
    nombre: str = ""
    empresa: str = ""
    contacto: str = ""
    descripcion: str = ""
    ultimo_mensaje: str = ""
    """Id del último mensaje procesado: evita responder dos veces al mismo reintento."""
    eco: str = ""
    """Texto de una selección ya respondida, para ignorar el mensaje que el widget pueda repetir."""
    faqs: str = ""
    """Ids de las preguntas frecuentes respondidas, separados por coma. Nunca el texto de la persona."""
    alcance: str = ""
    """`FUERA_DE_ALCANCE` si la consulta es de algo que DataMaq no toma."""

    ilegible: str = ""
    """`si` cuando la última respuesta a este paso no se entendió. Vacío al avanzar."""

    aclaracion: str = ""
    """Lo que contó al contestar otra pregunta. Llega al equipo, pero igual se le pregunta qué necesita."""

    @property
    def consulta(self) -> str:
        """Todo lo que la persona contó."""
        return "\n".join(filter(None, (self.descripcion, self.aclaracion)))

    def con(self, **cambios: object) -> "EstadoChat":
        return replace(self, **cambios)


@dataclass(frozen=True)
class MensajeBot:
    """Mensaje que el bot envía; con opciones se muestra como selección."""

    texto: str
    opciones: tuple[Opcion, ...] = ()
    marca: str = ""
    """Señal para el sitio (no la ve el visitante), p. ej. que la consulta quedó registrada."""


MARCA_CONSULTA_REGISTRADA = "consulta_registrada"
ATRIBUTO_SALUDADO = "saludado"
"""Atributo de la conversación: la abrió el panel del sitio, que ya saluda."""


FUERA_DE_ALCANCE = "fuera_de_alcance"


class Prioridad(StrEnum):
    """Orden de atención en la bandeja. Los valores son los de Chatwoot."""

    ALTA = "high"
    MEDIA = "medium"
    BAJA = "low"


@dataclass(frozen=True)
class RespuestaConocida:
    """Respuesta ya publicada a una pregunta frecuente."""

    id: str
    texto: str


@dataclass(frozen=True)
class SolicitudLead:
    """Datos reunidos por el bot para registrar la consulta como lead."""

    nombre: str
    empresa: str
    contacto: str
    linea: str
    localidad: str
    descripcion: str


@dataclass(frozen=True)
class ContextoChat:
    """Lo que el bot sabe de afuera de la conversación."""

    localidad_conocida: str = ""
    linea_conocida: str = ""
    con_adjunto: bool = False
    """El mensaje trae un archivo."""
    ya_saludo: bool = False
    """El panel del sitio ya mostró el saludo: el primer mensaje es la consulta."""
    vio_la_pregunta: bool = True
    """Falso si escribió varios mensajes seguidos y este salió antes de que le llegara la pregunta de este paso."""


@dataclass(frozen=True)
class Respuesta:
    """Resultado de procesar un mensaje: nuevo estado, qué decir y si hay que pasar a una persona."""

    estado: EstadoChat
    mensajes: tuple[MensajeBot, ...] = field(default_factory=tuple)
    derivar: bool = False
    lead: SolicitudLead | None = None
    prioridad: Prioridad | None = None
    """Solo al derivar."""


@dataclass(frozen=True)
class Espera:
    """El robot preguntó algo. Al vencer sin respuesta, la conversación pasa a una persona."""

    conversacion_id: int
    vence: datetime


@dataclass(frozen=True)
class ConversacionLeida:
    """Cómo está una conversación en Chatwoot, sin el texto de los mensajes."""

    id: int
    bandeja_id: int
    estado: str
    atributos: dict[str, object]
    ultimo_mensaje: datetime | None = None
    habla_el_visitante: bool = False
    """El último mensaje es del visitante: el robot todavía no le contestó."""
    contesto_una_persona: bool | None = None
    """Alguien del equipo ya le escribió, sin contar notas privadas. None si Chatwoot no lo dice."""


@dataclass(frozen=True)
class SesionChat:
    """Conversación del visitante. `contacto` es secreto: quien lo tiene puede leerla."""

    contacto: str
    conversacion: int


class Autor(StrEnum):
    """Quién escribió un mensaje, visto desde el sitio."""

    VISITANTE = "visitante"
    DATAMAQ = "datamaq"


@dataclass(frozen=True)
class ArchivoVisible:
    nombre: str
    url: str


@dataclass(frozen=True)
class MensajeVisible:
    """Mensaje tal como se le muestra al visitante."""

    id: int
    autor: Autor
    texto: str
    enviado: int
    """Segundos desde 1970 (UTC)."""
    opciones: tuple[str, ...] = ()
    archivos: tuple[ArchivoVisible, ...] = ()
    marca: str = ""


@dataclass(frozen=True)
class ArchivoRecibido:
    nombre: str
    tipo: str
    contenido: bytes


def titulo_de_linea(valor: str) -> str:
    return next((o.titulo for o in LINEAS if o.valor == valor), valor)
