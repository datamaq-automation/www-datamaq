"""src/domain/asistente/services/dialogo.py — Módulo asistente DataMaq."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import math
import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Final

from src.domain.asistente.value_objects import (
    _VACIAS,
    LARGO_MAXIMO,
    MARCA_CORREO,
    MARCA_TELEFONO,
    CatalogoDataMaq,
    Coincidencia,
    PreguntaFrecuente,
    Slots,
    TextoNormalizado,
    enmascarar,
    raiz,
    sin_tildes,
)

UMBRAL_POR_DEFECTO: Final = 0.35

_SIGNOS: Final = re.compile(r"[^\w<>\s]")
_RAICES_VACIAS: Final = frozenset(raiz(p) for p in _VACIAS)

_PATRON_SERVICIOS: Final[dict[str, tuple[str, ...]]] = {
    "factor_potencia": ("factor de potencia", "coseno", "cos fi", "cos phi", "reactiva", "544", "capacitor"),
    "potencia_contratada": (
        "potencia contratada",
        "demanda",
        "exceso",
        "pico",
        "capacidad ociosa",
        "303",
        "tele peritaje",
        "teleperitaje",
        "factura",
    ),
    "powermeter": ("powermeter", "smartplus", "gateway", "automate", "analizador", "modbus", "retrofit", "iot"),
    "planos": ("plano", "unifilar", "conforme a obra", "aea", "dwg", "dxf", "esquema"),
    "predios": ("predio", "submedicion", "sub medicion", "prorrateo", "inquilino", "galpon", "parque industrial"),
    "xubio": ("xubio", "erp", "contable", "api rest"),
    "cursos": ("curso", "capacitacion", "in company", "in-company", "masterclass", "taller"),
}

_REGLAS_INTENCION: Final[dict[str, tuple[str, ...]]] = {
    "persona": ("persona", "humano", "asesor", "tecnico", "agustin", "operador", "llamar", "whatsapp"),
    "precios": ("precio", "costo", "cuesta", "sale", "presupuesto", "tarifa", "abono", "mensual", "cuota", "pactar"),
    "cobertura": ("zona", "donde", "llegan", "atienden", "interior", "distancia", "gba"),
    "saludo": ("hola", "buenas", "buen dia", "buenos dias", "buenas tardes"),
}


def normalizar(texto: str) -> TextoNormalizado:
    """Enmascara datos sensibles y normaliza un mensaje para análisis NLP."""
    recortado = texto.strip()[:LARGO_MAXIMO]
    masc = enmascarar(recortado)
    limpio = _SIGNOS.sub(" ", sin_tildes(masc))
    palabras = tuple(p for p in limpio.split() if p)
    return TextoNormalizado(
        original=recortado,
        enmascarado=masc,
        limpio=" ".join(palabras),
        palabras=palabras,
    )


def terminos(texto: TextoNormalizado) -> list[str]:
    """Extrae raíces significativas filtrando palabras vacías."""
    return [raiz(p) for p in texto.palabras if p and raiz(p) not in _RAICES_VACIAS]


class IndiceFaq:
    """Índice vectorial TF-IDF con similitud coseno para preguntas frecuentes."""

    def __init__(self, preguntas: Sequence[PreguntaFrecuente], umbral: float = UMBRAL_POR_DEFECTO) -> None:
        if not 0.0 <= umbral <= 1.0:
            raise ValueError("El umbral de FAQ debe estar entre 0.0 y 1.0")
        self._umbral = umbral
        docs: list[tuple[str, list[str]]] = []
        df: dict[str, int] = {}
        for item in preguntas:
            tokens: list[str] = []
            for forma in item.formas:
                tokens.extend(terminos(normalizar(forma)))
            docs.append((item.id, tokens))
            for t in set(tokens):
                df[t] = df.get(t, 0) + 1
        n = max(len(docs), 1)
        self._idf: dict[str, float] = {t: math.log((n + 1) / (freq + 1)) + 1.0 for t, freq in df.items()}
        # Una palabra que ninguna pregunta usa es la que más distingue: pesa como la más rara.
        self._idf_desconocida = math.log(n + 1) + 1.0
        self._vectores: list[tuple[str, dict[str, float]]] = [(doc_id, self._vector(toks)) for doc_id, toks in docs]

    def buscar(self, texto: TextoNormalizado) -> Coincidencia | None:
        """Busca la FAQ más cercana si supera el umbral configurado."""
        consulta = self._vector(terminos(texto))
        if not consulta:
            return None
        mejor_id: str | None = None
        mejor_puntaje = 0.0
        for doc_id, vec in self._vectores:
            puntaje = _coseno(consulta, vec)
            if puntaje > mejor_puntaje:
                mejor_puntaje = puntaje
                mejor_id = doc_id
        if mejor_id is not None and mejor_puntaje >= self._umbral:
            return Coincidencia(id=mejor_id, puntaje=mejor_puntaje)
        return None

    def _vector(self, ts: Iterable[str]) -> dict[str, float]:
        conteo: dict[str, int] = {}
        total = 0
        for t in ts:
            conteo[t] = conteo.get(t, 0) + 1
            total += 1
        if total == 0:
            return {}
        return {t: (c / total) * self._idf.get(t, self._idf_desconocida) for t, c in conteo.items()}


def _coseno(a: Mapping[str, float], b: Mapping[str, float]) -> float:
    if not a or not b:
        return 0.0
    punto = sum(val * b.get(clave, 0.0) for clave, val in a.items())
    norma_a = math.sqrt(sum(v * v for v in a.values()))
    norma_b = math.sqrt(sum(v * v for v in b.values()))
    if norma_a == 0.0 or norma_b == 0.0:
        return 0.0
    return punto / (norma_a * norma_b)


def _extraer_servicio(limpio: str) -> str | None:
    for servicio, claves in _PATRON_SERVICIOS.items():
        if any(clave in limpio for clave in claves):
            return servicio
    return None


def _extraer_tarifa(limpio: str) -> str | None:
    if "t3 mt" in limpio or "t3_mt" in limpio or "media tension" in limpio:
        return "T3_MT"
    if "t3 bt" in limpio or "t3_bt" in limpio or "baja tension" in limpio or re.search(r"\bt3\b", limpio):
        return "T3_BT"
    if re.search(r"\bt2\b", limpio):
        return "T2"
    if re.search(r"\bt1\b", limpio):
        return "T1"
    return None


def _extraer_zona(limpio: str, catalogo: CatalogoDataMaq) -> str | None:
    for zona in catalogo.zonas_presenciales:
        if zona in limpio:
            return zona
    m = re.search(r"\b(?:en|desde|zona|localidad|parque)\s+([a-z]{3,}(?:\s+[a-z]{3,})?)", limpio)
    if m:
        candidato = m.group(1).strip()
        if candidato not in {"planta", "tablero", "edificio", "fabrica", "edenor", "edesur"}:
            return candidato
    return None


def _extraer_contacto(enmascarado: str, original: str) -> str | None:
    if MARCA_CORREO in enmascarado or MARCA_TELEFONO in enmascarado:
        return original.strip()
    return None


def extraer(texto: TextoNormalizado, catalogo: CatalogoDataMaq) -> Slots:
    """Extrae los slots del dominio DataMaq a partir del texto normalizado."""
    return Slots(
        servicio=_extraer_servicio(texto.limpio),
        tarifa=_extraer_tarifa(texto.limpio),
        zona=_extraer_zona(texto.limpio, catalogo),
        contacto=_extraer_contacto(texto.enmascarado, texto.original),
    )


def clasificar(texto: TextoNormalizado, slots: Slots) -> str:
    """Clasifica la intención principal del mensaje."""
    limpio = texto.limpio
    for clave in _REGLAS_INTENCION["persona"]:
        if clave in limpio:
            return "persona"
    if slots.servicio:
        return slots.servicio
    for intencion, claves in _REGLAS_INTENCION.items():
        if any(c in limpio for c in claves):
            return intencion
    return "otro"
