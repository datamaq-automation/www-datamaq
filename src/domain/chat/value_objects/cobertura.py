"""src/domain/chat/value_objects/cobertura.py — Reconoce lugares fuera de la cobertura en campo."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re
import unicodedata
from dataclasses import dataclass

_AMBA = ("caba", "capital federal", "gba", "amba", "zona norte")


def _plano(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in sin_tildes if not unicodedata.combining(c))


@dataclass(frozen=True)
class Cobertura:
    """Ante la duda no avisa: decirle «no llegamos» a quien sí está en zona cuesta un cliente."""

    dentro: tuple[str, ...] = ()
    fuera: tuple[str, ...] = ()

    def lejano_en(self, texto: str, *, en_una_frase: bool = False) -> str:
        """El lugar lejano que nombra el texto, o vacío. `en_una_frase` exige «en …»: «un tablero en Tandil»."""
        plano = _plano(texto)
        # «Salta 1200, Tigre» y «Av. Córdoba, CABA» son calles.
        if any(re.search(rf"\b{re.escape(_plano(lugar))}\b", plano) for lugar in (*self.dentro, *_AMBA)):
            return ""
        antes = r"\ben (?:la (?:ciudad|provincia) de )?" if en_una_frase else r"\b"
        return next((lugar for lugar in self.fuera if re.search(rf"{antes}{re.escape(_plano(lugar))}\b", plano)), "")
