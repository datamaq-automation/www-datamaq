"""src/adapters/chat/gateways/negativas.py — Reconoce a quien prefiere no dejar un teléfono ni un correo."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re
import unicodedata

_DATO = r"(?:(?:mis?|el|los|un|una|ningun|ese|esos|la|nada de) )*(?:datos?|tel\w*|cel\w*|numeros?|mail|e-?mail|correo|contacto|info\w*|nada)"
_DAR = r"(?:dejar|dar|pasar|compartir|decir|poner|mandar)(?:te|les|le)?(?:los?|las?)?"
_FIN = r"(?=$|[.,;!?])"
_NEGATIVA = re.compile(
    rf"^(?:no|paso|nada|chau|adios){_FIN}"
    rf"|\b(?:no quiero|prefiero (?:que )?no|mejor no){_FIN}"
    rf"|\b(?:no (?:quiero|quisiera|deseo|puedo|voy a|pienso|me gusta(?:ria)?)|prefiero no|mejor no) {_DAR}(?:{_FIN}| {_DATO}\b)"
    rf"|\b(?:no (?:te|les) (?:dejo|doy|paso)|no (?:dejo|doy|paso)) {_DATO}\b"
    # «El medidor quedó sin datos» cuenta un problema, no se niega.
    rf"|(?:^|\b(?:prefiero|mejor|quiero|seguir|sigamos|consultar) )sin (?:{_DAR} )?{_DATO}{_FIN}"
    rf"|\bno,? (?:muchas |mil )?gracias{_FIN}"
    rf"|\beso (?:es|era|seria) todo{_FIN}"
    rf"|\bnada mas{_FIN}"
    rf"|\bhasta (?:luego|pronto){_FIN}"
    r"|\b(?:despues|luego|mas tarde|otro dia|en otro momento) (?:(?:te|les|los|me) )?(?:escribo|llamo|contacto|comunico)\b"
    r"|\b(?:te|les|los|me) (?:escribo|llamo|contacto|comunico) (?:despues|luego|mas tarde|otro dia|en otro momento)\b"
)
_TRAE_UN_DATO = re.compile(r"\d{4}|@")
"""Aunque no se haya podido leer: conviene pedirlo de nuevo."""
_OFRECE_OTRO = re.compile(r"(?<!no )\b(?:te|les) (?:dejo|doy|paso|mando) (?:el|mi|un)\b|\bpero (?:si )?(?:te|les|mi)\b")
"""«No quiero dejar el correo, te paso el teléfono»."""


def _sin_acentos(texto: str) -> str:
    plano = "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", plano).strip()


def no_deja_datos(texto: str) -> bool:
    """Se niega o se despide. Ante la duda, no: el robot repregunta una vez más."""
    limpio = _sin_acentos(texto)
    return bool(_NEGATIVA.search(limpio)) and not _TRAE_UN_DATO.search(limpio) and not _OFRECE_OTRO.search(limpio)
