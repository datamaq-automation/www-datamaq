"""tests/unit/test_copy_sin_respaldo.py — El copy público no afirma lo que DataMaq no hace ni tiene (Issue #242).

Impide reintroducir en el copy público: obra o intervención en media tensión, "ISO 9001" y
"Matrícula COPIME". La medición en media tensión solo puede mencionarse con su condición:
conexión a los TI y TV existentes y operativos del cliente.
"""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent

# Copy público: contenidos, SEO, configuración, plantillas y los llms.txt. Se excluye el partial de CSS
# generado y data/core (guías y casos educativos, donde la media tensión se explica como tema técnico).
_GLOBS = (
    "data/content/*.yaml",
    "data/seo/*.yaml",
    "data/config/*.yaml",
    "data/meta/*.yaml",
    "templates/**/*.html",
    "static/llms.txt",
    "static/llms-full.txt",
)
_EXCLUIDOS = {"templates/sitio/partials/critical_css.html"}

_PROHIBIDOS_SIEMPRE = {
    "celdas MT": re.compile(r"celdas?\s+(de\s+)?(MT\b|media\s+tensi)", re.IGNORECASE),
    "ISO 9001": re.compile(r"ISO\s*9001", re.IGNORECASE),
    "Matrícula COPIME": re.compile(r"Matr[ií]cula\s+COPIME", re.IGNORECASE),
}
# Afirma obra, montaje o intervención en MT (las frases con negación se descartan antes).
_OBRA_MT = re.compile(
    r"(obras?|montaje|intervenci[oó]n(es)?|instalaci[oó]n|comisionamiento)\s+(de|en|sobre)\s+"
    r"(celdas?|subestaci|transformadores\s+de\s+potencia|media\s+tensi)",
    re.IGNORECASE,
)
_NEGACION = re.compile(r"\b(no\s+(se\s+)?(ejecut|hac|realiz)|sin\s+obras)", re.IGNORECASE)
_MEDICION_MT = re.compile(r"(medi\w+|medidores)\s+(en|sobre)\s+media\s+tensi[oó]n", re.IGNORECASE)


def _archivos() -> list[Path]:
    encontrados: list[Path] = []
    for patron in _GLOBS:
        encontrados.extend(REPO_ROOT.glob(patron))
    return sorted(p for p in encontrados if p.relative_to(REPO_ROOT).as_posix() not in _EXCLUIDOS)


def _segmentos_afirmativos(texto: str) -> list[str]:
    segmentos = re.split(r"[.\n\"]", texto)
    return [s for s in segmentos if not _NEGACION.search(s)]


def test_hay_copy_publico_para_revisar() -> None:
    assert len(_archivos()) > 20


def test_no_reaparecen_celdas_mt_iso_9001_ni_matricula_copime() -> None:
    errores: list[str] = []
    for archivo in _archivos():
        texto = archivo.read_text(encoding="utf-8")
        for nombre, patron in _PROHIBIDOS_SIEMPRE.items():
            if patron.search(texto):
                errores.append(f"{archivo.relative_to(REPO_ROOT)}: '{nombre}'")
    assert not errores, errores


def test_ninguna_pagina_afirma_obra_ni_intervencion_en_media_tension() -> None:
    errores: list[str] = []
    for archivo in _archivos():
        texto = archivo.read_text(encoding="utf-8")
        for segmento in _segmentos_afirmativos(texto):
            if _OBRA_MT.search(segmento):
                errores.append(f"{archivo.relative_to(REPO_ROOT)}: {segmento.strip()[:90]}")
    assert not errores, errores


def test_la_medicion_en_media_tension_menciona_ti_y_tv_existentes() -> None:
    errores: list[str] = []
    for archivo in _archivos():
        texto = archivo.read_text(encoding="utf-8")
        if _MEDICION_MT.search(texto) and "TI y TV" not in texto:
            errores.append(str(archivo.relative_to(REPO_ROOT)))
    assert not errores, errores
