"""tests/unit/test_prefijo_tailwind.py — El prefijo ``tw:`` de Tailwind v4 va primero (#262).
``tw:hover:underline`` genera CSS; ``hover:tw:underline`` no genera nada y falla en silencio (sin foco, sin
hover, sin breakpoint). Este test recorre las plantillas y el JS que arma clases y rechaza la forma inválida.
"""

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
CARPETAS = (REPO_ROOT / "templates", REPO_ROOT / "static" / "js")
EXTENSIONES = {".html", ".js"}
# <variante>: seguido de tw: (p. ej. hover:tw:, sm:tw:, focus-visible:tw:, group-open:tw:, dark:tw:).
PREFIJO_AL_FINAL = re.compile(r"(?<![\w:-])(?:[a-z0-9\[\]&>_.-]+:)+tw:[^\s\"'}]")


def _archivos() -> list[Path]:
    return [r for c in CARPETAS for r in c.rglob("*") if r.suffix in EXTENSIONES and r.is_file()]


def test_ninguna_clase_pone_el_prefijo_tw_despues_de_una_variante() -> None:
    infractoras: list[str] = []
    for ruta in _archivos():
        texto = ruta.read_text(encoding="utf-8")
        for coincidencia in PREFIJO_AL_FINAL.finditer(texto):
            linea = texto.count("\n", 0, coincidencia.start()) + 1
            infractoras.append(f"{ruta.relative_to(REPO_ROOT)}:{linea} {coincidencia.group(0)}")
    assert infractoras == [], "usar tw:<variante>:<utilidad>, no <variante>:tw:<utilidad>"


def test_el_detector_reconoce_la_forma_invalida_y_acepta_la_valida() -> None:
    for mala in ("hover:tw:underline", "sm:tw:grid-cols-2", "focus-visible:tw:ring-2", "group-open:tw:rotate-180"):
        assert PREFIJO_AL_FINAL.search(f'class="{mala}"'), mala
    for buena in ("tw:hover:underline", "tw:sm:grid-cols-2", "tw:focus:border-dm-accent-orange"):
        assert not PREFIJO_AL_FINAL.search(f'class="{buena}"'), buena
