"""tests/unit/test_textos_seguridad_electrica.py — Ningún texto lleva a alguien a abrir un tablero (NC-2026-008)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re
from pathlib import Path
from urllib.parse import unquote

import pytest

RAIZ = Path(__file__).resolve().parents[2]
EQUIPO = r"(tablero|gabinete|caja de bornes|bornera|interruptor general)"
PEDIDO = re.compile(
    rf"\b(abr[ií]|abrir|destapá|revisá|revisar|mirá|buscá|medí|medir|fotografiá|fotos?)\b[^.,:;]{{0,80}}\b{EQUIPO}",
    re.IGNORECASE,
)
ACLARACION = re.compile(r"cerrado|sin abrir|personal electricista habilitado", re.IGNORECASE)


def _pide_actuar(linea: str) -> bool:
    texto = unquote(linea)
    return bool(PEDIDO.search(texto)) and not ACLARACION.search(texto)


@pytest.mark.parametrize(
    "linea",
    [
        "Nos contás qué querés medir y nos mandás fotos del tablero y los datos de los interruptores.",
        "Abrí (con el equipo desenergizado y bloqueado) la caja de bornes de un motor trifásico.",
        "Después revisá un tablero real: ¿el térmico está regulado?",
        "**Medir en el tablero** si la demanda varía mucho.",
        "?text=Te%20env%C3%ADo%20la%20foto%20de%20mi%20factura%20o%20tablero",
    ],
)
def test_reconoce_los_textos_que_ya_se_corrigieron(linea: str) -> None:
    assert _pide_actuar(linea)


def test_ningun_texto_del_sitio_pide_actuar_en_un_tablero() -> None:
    archivos = [
        ruta
        for carpeta, patrones in (("data", ("*.yaml", "*.md")), ("templates", ("*.html",)))
        for patron in patrones
        for ruta in sorted((RAIZ / carpeta).rglob(patron))
        if "archive" not in ruta.parts
    ]
    assert len(archivos) > 100
    hallados = [
        f"{ruta.relative_to(RAIZ)}:{n}: {linea.strip()[:200]}"
        for ruta in archivos
        for n, linea in enumerate(ruta.read_text(encoding="utf-8").splitlines(), 1)
        if _pide_actuar(linea)
    ]
    assert not hallados, "Aclarar que va cerrado o quién lo hace:\n" + "\n".join(hallados)
