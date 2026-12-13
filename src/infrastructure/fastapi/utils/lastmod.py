"""src/infrastructure/fastapi/utils/lastmod.py — lastmod real por URL del sitemap (issue #107).
# SPDX-License-Identifier: AGPL-3.0-or-later

Google usa <lastmod> solo si es consistente y verificablemente preciso (Search
Central). El mtime de los archivos no sirve: en un checkout es la fecha del deploy.
La fecha de cada URL es la del último commit que tocó sus archivos fuente en data/.
Sin git disponible, las URLs salen sin <lastmod> en vez de con una fecha falsa.

Search Central define lastmod como la fecha del último cambio *significativo*
(contenido principal, datos estructurados o enlaces). Un commit que solo toca
metadatos (title, meta description), formato o comentarios no cuenta. Se excluye
de dos maneras:
- con el trailer `Sitemap-Lastmod: ignorar` en el mensaje del commit (de acá en adelante);
- con su hash en data/config/sitemap_lastmod.yaml (para commits ya hechos).
"""

import shutil
import subprocess
from collections.abc import Iterable
from functools import lru_cache

_SEPARADOR = "\x00"
_CAMPO = "\x1f"
TRAILER = "Sitemap-Lastmod"
VALOR_IGNORAR = "ignorar"
_FORMATO = f"%x00%H%x1f%cs%x1f%(trailers:key={TRAILER},valueonly,separator=%x2C)"


def _commit_ignorado(hash_commit: str, trailer: str, ignorados: frozenset[str]) -> bool:
    if VALOR_IGNORAR in (valor.strip().lower() for valor in trailer.split(",")):
        return True
    return bool(hash_commit) and hash_commit in ignorados


def parsear_git_log(salida: str, ignorados: frozenset[str] = frozenset()) -> dict[str, str]:
    """Salida de `git log --format=<_FORMATO> --name-only` → {archivo: fecha más reciente}.

    Cada commit empieza con una línea `\\x00<hash>\\x1f<fecha>\\x1f<trailer>`; también se
    acepta `\\x00<fecha>` sola. git log lista primero los commits más nuevos: la primera
    fecha vista de cada archivo es la de su último cambio. Los archivos de un commit
    ignorado no cuentan, así que toman la fecha de su cambio anterior.
    """
    fechas: dict[str, str] = {}
    fecha_commit = ""
    for linea in salida.splitlines():
        if linea.startswith(_SEPARADOR):
            campos: list[str] = linea[len(_SEPARADOR) :].split(_CAMPO)
            if len(campos) == 1:
                hash_commit, fecha, trailer = "", campos[0], ""
            else:
                hash_commit, fecha, trailer = (campos + ["", ""])[:3]
            fecha_commit = "" if _commit_ignorado(hash_commit.strip(), trailer, ignorados) else fecha.strip()
        elif linea.strip() and fecha_commit:
            fechas.setdefault(linea.strip(), fecha_commit)
    return fechas


@lru_cache(maxsize=4)
def fechas_por_archivo(raiz: str = ".", ignorados: frozenset[str] = frozenset()) -> dict[str, str]:
    """Fecha (YYYY-MM-DD) del último cambio significativo de cada archivo de data/. Vacío si git no está."""
    git_bin = shutil.which("git")
    if not git_bin:
        return {}
    try:
        resultado = subprocess.run(  # noqa: S603  # argumentos fijos de git, sin shell
            [git_bin, "log", f"--format={_FORMATO}", "--name-only", "--no-renames", "--", "data"],
            cwd=raiz,
            capture_output=True,
            text=True,
            timeout=15,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return {}
    return parsear_git_log(resultado.stdout, ignorados)


def ultima_fecha(fechas: dict[str, str], fuentes: Iterable[str]) -> str | None:
    """Fecha más reciente entre los archivos que coinciden con alguna fuente (archivo o carpeta)."""
    prefijos: list[str] = [fuente.rstrip("/") for fuente in fuentes]
    candidatas: list[str] = [
        fecha
        for archivo, fecha in fechas.items()
        if any(archivo == prefijo or archivo.startswith(prefijo + "/") for prefijo in prefijos)
    ]
    return max(candidatas) if candidatas else None


def fecha_modificacion(ignorados: frozenset[str], fuentes: Iterable[str], publicado: str | None) -> str | None:
    """dateModified del JSON-LD: la misma fecha del <lastmod> del sitemap, nunca anterior a la publicación."""
    modificado = ultima_fecha(fechas_por_archivo(ignorados=ignorados), fuentes)
    candidatas: list[str] = [f for f in (modificado, publicado) if f]
    return max(candidatas) if candidatas else None
