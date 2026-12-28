"""src/domain/leads/telefono.py — Lee un teléfono solo cuando no admite otra lectura."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re

_NUMERO = re.compile(r"\+?\(?\d[\d\s().-]*\d")
# Los códigos de área argentinos empiezan así. Descarta números locales con un horario pegado, y fechas.
_ARGENTINO = re.compile(r"(?:(54)(9?)0?|0|9)?((?:11|2[2-9]|3[3-8])\d{8})")


def _con_horario_pegado(numero: str) -> bool:
    """«2255-1234 17»: lo último es más corto que cualquier parte final de un teléfono."""
    grupos: list[str] = re.findall(r"\d+", numero)
    return len(grupos[-1]) < 3 and any(len(grupo) > 3 for grupo in grupos)


def para_whatsapp(telefono: str) -> str:
    """Los dígitos para `wa.me`, con código de país. Vacío ante la duda: el enlace abriría un chat con otra persona."""
    texto = telefono.strip()
    if not _NUMERO.fullmatch(texto) or _con_horario_pegado(texto):
        return ""
    digitos = re.sub(r"\D", "", texto)
    sin_ceros = digitos.removeprefix("00")
    if (texto.startswith("+") or sin_ceros != digitos) and not sin_ceros.startswith("54"):
        return sin_ceros if 10 <= len(sin_ceros) <= 15 else ""
    argentino = _ARGENTINO.fullmatch(sin_ceros)
    if argentino is None:
        return ""
    pais, movil, nacional = argentino.groups()
    return f"54{nacional}" if pais and not movil else f"549{nacional}"


def telefono_en(frase: str) -> str:
    """El número tal como está escrito, si todos los dígitos de la frase son de ese único teléfono."""
    numeros: list[str] = _NUMERO.findall(frase)
    if len(numeros) != 1 or len(re.sub(r"\D", "", numeros[0])) != len(re.sub(r"\D", "", frase)):
        return ""
    return numeros[0] if para_whatsapp(numeros[0]) else ""
