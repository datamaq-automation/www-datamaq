"""src/adapters/chat/gateways/negativas.py — Reconoce a quien prefiere no dejar un teléfono ni un correo."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re
import unicodedata

_CANAL = r"(?:tel(?:efono)?s?|cel(?:ular)?(?:es)?|celu|whatsapp|wsp|wpp|(?:e-?)?mails?|correos?)"
_PROPIO = rf"(?:(?:(?:mis?|el|los|un|una|ningun|ese) )?(?:{_CANAL}|contacto)|mis? (?:datos?|numeros?|info\w*)|datos (?:personales|de contacto))"
_PROPIOS = rf"(?:ni )?{_PROPIO}(?:(?:,? (?:ni|o|y) ){_PROPIO})*"
_CUALQUIERA = r"(?:(?:ningun|un|el|los) )?(?:datos?|numeros?|nada|info\w*)"
_DAR = r"(?:dejar|dar|pasar|compartir|decir|poner|mandar)(?:te|les|le)?(?:los?|las?)?"
_NO_QUIERE = r"(?:no (?:quiero|quisiera|deseo|voy a|pienso|me gusta(?:ria)?)|prefiero (?:que )?no|mejor no)"
_CUANDO = r"(?:despues|luego|mas tarde|otro dia|en otro momento)"
_ESCRIBE = r"(?:escribo|llamo|contacto|comunico)"

_CLARA = re.compile(
    rf"\b(?:{_NO_QUIERE}|no puedo) {_DAR} {_PROPIOS}\b"
    rf"|\b{_NO_QUIERE} {_DAR} {_CUALQUIERA}$"
    rf"|\b(?:no (?:te |les )?(?:dejo|doy|paso)|sin {_DAR}) (?:{_PROPIOS}\b|{_CUALQUIERA}$)"
    rf"|\b{_CUANDO} (?:(?:te|les|los|me) )?{_ESCRIBE}\b(?: por {_CANAL})?"
    rf"|\b(?:te|les|los|me) {_ESCRIBE} {_CUANDO}\b(?: por {_CANAL})?"
)
"""Alcanza con una parte del mensaje, aunque el resto cuente otra cosa."""
_CORTA = re.compile(
    rf"no|nada|paso|no quiero|prefiero (?:que )?no|mejor no|{_NO_QUIERE} {_DAR}|nada mas|(?:y )?eso (?:es|era|seria) todo"
    r"|(?:no )?(?:muchas |mil )?gracias|chau|adios|hasta (?:luego|pronto)"
    r"|(?:(?:prefiero|mejor|quiero|seguir|sigamos|consultar) )*sin (?:mis )?datos"
)
"""«Quiero un presupuesto, nada más» no se niega: estas valen solo si no hay otra cosa en el mensaje."""
_CORTESIA = re.compile(r"(?:ok|dale|bueno|(?:muchas |mil )?gracias)(?: igual)?")
_NOMBRA_UN_CANAL = re.compile(rf"\b{_CANAL}\b")
_TRAE_UN_DATO = re.compile(r"\d{4}|@")
"""Aunque no se haya podido leer: conviene pedirlo de nuevo."""


def _partes(texto: str) -> list[str]:
    """Las frases del mensaje, en minúscula y sin acentos."""
    plano = "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if not unicodedata.combining(c))
    return [parte for p in re.split(r"[.,;:!¡?¿\n]+", plano) if (parte := " ".join(p.split()))]


def no_deja_datos(texto: str) -> bool:
    """Se niega o se despide. Ante la duda, no: el robot repregunta una vez más."""
    partes = _partes(texto)
    if _TRAE_UN_DATO.search(texto):
        return False
    resto = [_CLARA.sub("", parte).strip() for parte in partes]
    if any(_NOMBRA_UN_CANAL.search(parte) for parte in resto):
        return False  # Se niega a uno y ofrece otro: «no quiero dejar el correo, prefiero por teléfono».
    if resto != partes:
        return True
    dichas = [parte for parte in partes if not _CORTESIA.fullmatch(parte)]
    return bool(dichas) and all(_CORTA.fullmatch(parte) for parte in dichas)
