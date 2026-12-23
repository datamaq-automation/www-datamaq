"""tests/unit/soporte/arbol_js.py — Copia static/js a un directorio temporal para importar los módulos desde Node.

El package.json del repo es commonjs, así que Node no puede importar static/js en su lugar. La copia
conserva los imports relativos, que una data URL no resuelve.
"""

import atexit
import shutil
import tempfile
from functools import lru_cache
from pathlib import Path

JS_DIR = Path(__file__).resolve().parents[3] / "static" / "js"


def _nueva_copia() -> Path:
    destino = Path(tempfile.mkdtemp(prefix="arbol-js-"))
    atexit.register(shutil.rmtree, destino, ignore_errors=True)
    shutil.copytree(JS_DIR, destino, dirs_exist_ok=True)
    (destino / "package.json").write_text('{"type": "module"}', encoding="utf-8")
    return destino


@lru_cache(maxsize=1)
def _copia() -> Path:
    return _nueva_copia()


def fuentes(carpeta: str) -> str:
    """Texto de todos los módulos de una carpeta de static/js, para buscar lo que no debe aparecer."""
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted((JS_DIR / carpeta).glob("*.js")))


def url_con_dobles(relativa: str, dobles: dict[str, str]) -> str:
    """Como `url_modulo`, con los módulos de `dobles` (ruta → código) reemplazados en una copia propia."""
    copia = _nueva_copia()
    for ruta, codigo in dobles.items():
        (copia / ruta).write_text(codigo, encoding="utf-8")
    return (copia / relativa).as_uri()


def url_modulo(relativa: str) -> str:
    """URL file:// de un módulo de static/js, por ejemplo "atribucion/arranque.js"."""
    return (_copia() / relativa).as_uri()
