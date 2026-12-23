"""src/domain/asistente/value_objects.py — Módulo asistente DataMaq."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from typing import Final

ESTADOS: Final = ("saludo", "consulta", "confirmacion", "contacto", "cierre", "derivada")
REQUERIDOS: Final = ("servicio", "tarifa", "zona")
FALLOS_PARA_DERIVAR: Final = 2
LARGO_MAXIMO: Final = 500

SERVICIOS_VALIDOS: Final = (
    "factor_potencia",
    "potencia_contratada",
    "powermeter",
    "planos",
    "predios",
    "xubio",
    "cursos",
)

TARIFAS_VALIDAS: Final = ("T1", "T2", "T3_BT", "T3_MT")

MARCA_CORREO: Final = "<correo>"
MARCA_TELEFONO: Final = "<telefono>"

_PATRON_CORREO: Final = re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b", re.IGNORECASE)
_PATRON_TELEFONO: Final = re.compile(r"(?:\+?\d[\d\s\-()]{6,}\d)")

_VACIAS: Final = frozenset(
    {
        "a",
        "al",
        "algo",
        "con",
        "como",
        "cual",
        "cuales",
        "de",
        "del",
        "el",
        "ella",
        "en",
        "es",
        "esa",
        "ese",
        "eso",
        "esta",
        "este",
        "esto",
        "hola",
        "la",
        "las",
        "le",
        "les",
        "lo",
        "los",
        "me",
        "mi",
        "necesito",
        "o",
        "para",
        "por",
        "que",
        "quiero",
        "se",
        "si",
        "sin",
        "sobre",
        "su",
        "te",
        "tengo",
        "tu",
        "un",
        "una",
        "unos",
        "y",
    }
)

_SI: Final = frozenset({"si", "dale", "ok", "correcto", "perfecto", "exacto", "confirmo", "claro"})
_NO: Final = frozenset({"no", "incorrecto", "cambiar", "mal", "corregir", "negativo"})
_SI_NO: Final = _SI | _NO


def sin_tildes(texto: str) -> str:
    """Elimina diacríticos conservando la ñ y convierte a minúsculas."""
    descompuesto = unicodedata.normalize("NFD", texto)
    limpio = "".join(c for c in descompuesto if unicodedata.category(c) != "Mn")
    return limpio.lower()


def raiz(palabra: str) -> str:
    """Lematización ligera por sufijos comunes en español para matching de raíces."""
    p = sin_tildes(palabra.strip())
    if len(p) <= 4:
        return p
    for suf in ("ciones", "cion", "mientos", "miento", "adores", "ador", "mente", "idades", "idad", "es", "s"):
        if p.endswith(suf) and len(p) - len(suf) >= 4:
            return p[: -len(suf)]
    return p


def enmascarar(texto: str) -> str:
    """Reemplaza correos y teléfonos por marcadores antes de procesar o persistir."""
    sin_correo = _PATRON_CORREO.sub(MARCA_CORREO, texto)
    return _PATRON_TELEFONO.sub(MARCA_TELEFONO, sin_correo)


@dataclass(frozen=True, slots=True)
class SenalAudio:
    """Señal PCM normalizada en rango [-1.0, 1.0] con su frecuencia de muestreo."""

    muestras: tuple[float, ...]
    frecuencia_muestreo: int


@dataclass(frozen=True, slots=True)
class MensajeOperador:
    """Mensaje entrante de un operador humano desde Chatwoot."""

    id_remoto: str
    contenido: str
    creado_en: str = ""


@dataclass(frozen=True, slots=True)
class Slots:
    """Datos estructurados extraídos durante la conversación con DataMaq."""

    servicio: str | None = None
    tarifa: str | None = None
    zona: str | None = None
    contacto: str | None = None

    def completos(self) -> bool:
        """Indica si los campos técnicos mínimos (servicio, tarifa, zona) están completos."""
        return all(getattr(self, campo) is not None for campo in REQUERIDOS)

    def faltantes(self) -> tuple[str, ...]:
        """Devuelve en orden los campos requeridos que aún faltan."""
        return tuple(campo for campo in REQUERIDOS if getattr(self, campo) is None)


@dataclass(frozen=True, slots=True)
class TextoNormalizado:
    """Representación normalizada de un mensaje de usuario."""

    original: str
    enmascarado: str
    limpio: str
    palabras: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class PreguntaFrecuente:
    """Entrada de FAQ con sus variantes de consulta."""

    id: str
    formas: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Coincidencia:
    """Resultado de búsqueda en FAQ con su puntaje de similitud coseno."""

    id: str
    puntaje: float


@dataclass(frozen=True, slots=True)
class Opcion:
    """Opción sugerida en pantalla para el usuario."""

    clave: str
    etiqueta: str


@dataclass(frozen=True, slots=True)
class Respuesta:
    """Respuesta estructurada del dominio hacia la capa de aplicación."""

    clave: str
    parametros: dict[str, str] = field(default_factory=lambda: dict[str, str]())
    opciones: tuple[Opcion, ...] = ()
    faq_id: str | None = None


@dataclass(frozen=True, slots=True)
class TarifaPlan:
    """Plan/servicio leído desde data/content/planes.yaml."""

    id: str
    nombre: str
    precio: str


@dataclass(frozen=True, slots=True)
class CatalogoDataMaq:
    """Catálogo de servicios y tarifas vigentes leídas desde data/content/planes.yaml."""

    planes: tuple[TarifaPlan, ...] = ()
    zonas_presenciales: tuple[str, ...] = (
        "garin",
        "pilar",
        "escobar",
        "tigre",
        "campana",
        "san martin",
        "malvinas argentinas",
        "vicente lopez",
        "san isidro",
        "san fernando",
        "jose c paz",
        "zarate",
        "pacheco",
        "benavidez",
        "nordelta",
        "tortuguitas",
        "villa martelli",
        "munro",
        "boulogne",
    )

    def precio_de(self, plan_id: str) -> str:
        """Devuelve el precio oficial aprobado o 'A cotizar' si no hay tarifa cerrada."""
        for plan in self.planes:
            if plan.id == plan_id and plan.precio.strip():
                return plan.precio.strip()
        return "A cotizar"
