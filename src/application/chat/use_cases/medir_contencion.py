"""src/application/chat/use_cases/medir_contencion.py — Cuántas conversaciones resolvió el bot sin una persona."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re
from collections.abc import Iterable
from dataclasses import dataclass

_VUELTA = re.compile(r"\[Chat\] Vuelta: conversacion=(\S+) derivada=(si|no) faqs=(\S+)")


@dataclass(frozen=True)
class Contencion:
    """Conteo por conversación, sin contenido de los mensajes."""

    total: int
    derivadas: int
    resueltas: int
    """Recibieron una respuesta y no pasaron a una persona."""
    abandonadas: int
    """Ni respuesta ni persona: vigilarlas evita confundir contención con gente que se fue."""
    preguntas: dict[str, int]

    @property
    def tasa(self) -> float:
        return self.resueltas / self.total if self.total else 0.0


def medir_contencion(lineas: Iterable[str]) -> Contencion:
    """Lee las líneas `[Chat] Vuelta` del registro de la aplicación."""
    derivada: dict[str, bool] = {}
    faqs: dict[str, set[str]] = {}
    for linea in lineas:
        hallada = _VUELTA.search(linea)
        if hallada is None:
            continue
        conversacion, si, ids = hallada.groups()
        derivada[conversacion] = derivada.get(conversacion, False) or si == "si"
        faqs.setdefault(conversacion, set()).update(i for i in ids.split(",") if i != "-")
    preguntas: dict[str, int] = {}
    for ids_vistos in faqs.values():
        for i in ids_vistos:
            preguntas[i] = preguntas.get(i, 0) + 1
    resueltas = sum(1 for c, d in derivada.items() if not d and faqs[c])
    derivadas = sum(derivada.values())
    return Contencion(
        total=len(derivada),
        derivadas=derivadas,
        resueltas=resueltas,
        abandonadas=len(derivada) - derivadas - resueltas,
        preguntas=dict(sorted(preguntas.items(), key=lambda par: (-par[1], par[0]))),
    )
