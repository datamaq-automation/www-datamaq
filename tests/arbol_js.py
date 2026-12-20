"""tests/arbol_js.py — Copia static/js a un directorio temporal para importar los módulos desde Node.

El package.json del repo es commonjs, así que Node no puede importar static/js en su lugar. La copia
conserva los imports relativos, que una data URL no resuelve.
"""

import atexit
import shutil
import tempfile
from functools import lru_cache
from pathlib import Path

JS_DIR = Path(__file__).resolve().parent.parent / "static" / "js"


@lru_cache(maxsize=1)
def _copia() -> Path:
    destino = Path(tempfile.mkdtemp(prefix="arbol-js-"))
    atexit.register(shutil.rmtree, destino, ignore_errors=True)
    shutil.copytree(JS_DIR, destino, dirs_exist_ok=True)
    (destino / "package.json").write_text('{"type": "module"}', encoding="utf-8")
    return destino


def url_modulo(relativa: str) -> str:
    """URL file:// de un módulo de static/js, por ejemplo "atribucion/arranque.js"."""
    return (_copia() / relativa).as_uri()
