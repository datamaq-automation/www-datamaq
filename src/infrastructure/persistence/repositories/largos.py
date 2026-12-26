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


def _telefono_compacto(texto: str) -> str | None:
    """Solo si todo el texto es un número. Buscarlo entre palabras, horarios o fechas podría guardar uno falso."""
    numero = re.sub(r"[\s().-]", "", texto)
    return numero if re.fullmatch(r"\+?\d{8,15}", numero) else None


def _ajustar(campo: str, valor: str, maximo: int | None) -> str | None:
    if maximo is None or len(valor) <= maximo:
        return valor
    # Un contacto recortado parecería bueno y no serviría.
    if campo == "phone":
        return _telefono_compacto(valor)
    return None if campo == "email" else valor[:maximo]


def _con_contacto_original(datos: dict[str, Any], ajustados: dict[str, Any]) -> Any:
    """Lo que la persona escribió como contacto no se pierde: pasa al comienzo del comentario."""
    comentario = datos.get("comment")
    originales = [f"Contacto que escribió: {datos[c]}" for c in ("phone", "email") if ajustados.get(c) != datos.get(c)]
    return "\n".join([*originales, comentario]) if isinstance(comentario, str) else comentario


def ajustar_a_columnas(datos: dict[str, Any], tabla: Table) -> tuple[dict[str, Any], list[str]]:
    """Copia de `datos` que entra en `tabla`, y los campos que hubo que tocar (solo el nombre, para el registro)."""
    ajustados = dict(datos)
    columnas = [c for c in tabla.columns if isinstance(datos.get(c.name), str) and isinstance(c.type, String)]
    largos = [c for c in columnas if isinstance(c.type, Text)]
    for columna in columnas:
        if not isinstance(columna.type, Text):
            ajustados[columna.name] = _ajustar(columna.name, datos[columna.name], getattr(columna.type, "length", None))
    if "comment" in datos:
        ajustados["comment"] = _con_contacto_original(datos, ajustados)
    for columna in largos:
        ajustados[columna.name] = _prefijo_mas_largo(ajustados[columna.name], lambda t: _bytes(t) <= BYTES_DE_TEXT)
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
