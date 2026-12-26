"""src/infrastructure/persistence/repositories/largos.py — Ajusta una consulta al largo de las columnas antes de guardarla."""
# SPDX-License-Identifier: AGPL-3.0-or-later
# La base no avisa: en modo no estricto MySQL recorta en silencio (también a mitad de un JSON) y en modo estricto
# rechaza la consulta entera. SQLite no controla nada.

import hashlib
import json
import re
from collections.abc import Callable
from typing import Any

from sqlalchemy import String, Table, Text

BYTES_DE_TEXT = 65535
LARGO_DE_CLAVE = 36


def _bytes(texto: str) -> int:
    return len(texto.encode())


def _prefijo_mas_largo(texto: str, entra: Callable[[str], bool]) -> str:
    """Por caracteres: cortar por bytes partiría un acento o un emoji."""
    if entra(texto):
        return texto
    desde, hasta = 0, len(texto)
    while desde < hasta:
        medio = (desde + hasta + 1) // 2
        if entra(texto[:medio]):
            desde = medio
        else:
            hasta = medio - 1
    return texto[:desde]


def _unico_telefono(texto: str) -> str | None:
    """Los dígitos del teléfono que haya en `texto`. None si no hay uno solo: juntarlos daría un número falso."""
    numeros = [re.sub(r"[^\d+]", "", n) for n in re.findall(r"\+?\(?\d[\d\s().-]{6,}\d", texto)]
    telefonos = [n for n in numeros if 8 <= len(n.lstrip("+")) <= 13]
    return telefonos[0] if len(telefonos) == 1 else None


def _ajustar(campo: str, valor: str, maximo: int) -> str | None:
    if len(valor) <= maximo:
        return valor
    # Un contacto recortado parecería bueno y no serviría.
    if campo == "phone":
        return _unico_telefono(valor)
    return None if campo == "email" else valor[:maximo]


def ajustar_a_columnas(datos: dict[str, Any], tabla: Table) -> tuple[dict[str, Any], list[str]]:
    """Copia de `datos` que entra en `tabla`, y los campos que hubo que tocar (solo el nombre, para el registro)."""
    ajustados = dict(datos)
    for columna in tabla.columns:
        valor = datos.get(columna.name)
        if isinstance(valor, str) and not isinstance(columna.type, Text) and isinstance(columna.type, String):
            ajustados[columna.name] = _ajustar(columna.name, valor, columna.type.length or len(valor))
    # Lo que la persona escribió como contacto no se pierde: pasa al comienzo del comentario.
    originales = [str(datos[c]) for c in ("phone", "email") if c in datos and ajustados[c] != datos[c]]
    if originales and isinstance(datos.get("comment"), str):
        ajustados["comment"] = "\n".join([*(f"Contacto que escribió: {o}" for o in originales), datos["comment"]])
    for columna in tabla.columns:
        valor = ajustados.get(columna.name)
        if isinstance(valor, str) and isinstance(columna.type, Text):
            ajustados[columna.name] = _prefijo_mas_largo(valor, lambda t: _bytes(t) <= BYTES_DE_TEXT)
    return ajustados, [campo for campo, valor in ajustados.items() if valor != datos[campo]]


def clave_que_entra(clave: str) -> str:
    """Recortar una clave larga podría hacerla chocar con otra, y un reintento no la encontraría."""
    return clave if len(clave) <= LARGO_DE_CLAVE else hashlib.sha256(clave.encode()).hexdigest()[:LARGO_DE_CLAVE]


def serializar_aviso(aviso: dict[str, Any]) -> str:
    """El aviso pendiente en JSON. Si no entra en la columna se acorta el comentario, nunca el JSON."""

    def _json(comentario: Any) -> str:
        # Sin escapar acentos ni emojis: escapados ocupan hasta el triple.
        return json.dumps(
            {**aviso, "comment": comentario} if "comment" in aviso else aviso, default=str, ensure_ascii=False
        )

    comentario = aviso.get("comment")
    if isinstance(comentario, str):
        comentario = _prefijo_mas_largo(comentario, lambda c: _bytes(_json(c)) <= BYTES_DE_TEXT)
    return _json(comentario)
