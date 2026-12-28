# SPDX-License-Identifier: AGPL-3.0-or-later
"""src/infrastructure/cli/comprobar_despliegue.py — Comprobaciones que hace scripts/deploy-server.sh en el servidor.

Uso:
  comprobar_despliegue.py importar
  comprobar_despliegue.py sitio CARPETA {true|false}      # true: staging
  comprobar_despliegue.py salud URL COMMIT
  comprobar_despliegue.py humo URL {true|false}           # solo avisa, nunca falla
"""

import importlib
import sys
import urllib.error
import urllib.request
from collections.abc import Callable
from pathlib import Path

APP = "src.infrastructure.fastapi.app"
OBLIGATORIOS = ("index.html", "404.html", "sitemap.xml", "landing/calidad-energia/index.html")
LARGO_MINIMO = 7
"""Letras del commit que alcanzan para reconocerlo: git puede abreviarlo con más."""
META_NOINDEX = "<meta name='robots' content='noindex, nofollow'>"
NAVEGADOR = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
)


def _decir(texto: str) -> None:
    sys.stdout.write(texto + "\n")


def _es_staging(valor: str) -> bool:
    return valor.lower() == "true"


def importar() -> int:
    """La aplicación tiene que poder importarse antes de reiniciar el servicio."""
    importlib.import_module(APP)
    return 0


def sitio(carpeta: str, staging: str) -> int:
    """El sitio generado está completo, usa la URL base y lleva `noindex` solo en staging."""
    # Se importa acá: las otras comprobaciones tienen que correr aunque la configuración esté rota.
    from src.infrastructure.settings.config import config

    raiz = Path(carpeta)
    faltantes = [ruta for ruta in OBLIGATORIOS if not (raiz / ruta).is_file()]
    if faltantes:
        _decir(f"ERROR: Faltan archivos generados en {raiz}: {faltantes}")
        return 1
    inicio = (raiz / "index.html").read_text(encoding="utf-8")
    base_url = config.BASE_URL.rstrip("/")
    if base_url not in inicio:
        _decir(f"ERROR: BASE_URL ({base_url}) no aparece en {raiz / 'index.html'}")
        return 1
    if _es_staging(staging) and META_NOINDEX not in inicio:
        _decir("ERROR: En staging falta meta robots noindex en index.html")
        return 1
    if not _es_staging(staging) and META_NOINDEX in inicio:
        _decir("ERROR: En producción index.html contiene noindex")
        return 1
    _decir(f"✅ Verificación de {raiz} OK (BASE_URL={base_url}, staging={staging}).")
    return 0


def salud(url: str, commit: str) -> int:
    """El servicio responde 200 y sirve el commit esperado."""
    esperado = commit.lower()
    pedido = urllib.request.Request(url, headers={"User-Agent": "Datamaq-Deploy-HealthCheck/1.0"})  # noqa: S310  # URL del despliegue
    try:
        with urllib.request.urlopen(pedido, timeout=5) as respuesta:  # noqa: S310  # URL del despliegue
            estado = respuesta.status
            sha = respuesta.headers.get("x-commit-sha", "").strip().lower()
    except urllib.error.HTTPError as e:
        _decir(f"HTTP_ERROR: {e.code} ({e.reason})")
        return 1
    except Exception as e:
        _decir(f"{type(e).__name__}: {e}")
        return 1
    if estado != 200:
        _decir(f"HTTP_STATUS: {estado}")
        return 1
    if esperado and not (len(sha) >= LARGO_MINIMO and esperado.startswith(sha)):
        _decir(f"MISMATCH: status=200 pero x-commit-sha={sha} (esperado={esperado})")
        return 2
    _decir(f"OK: status=200 x-commit-sha={sha}")
    return 0


def humo(url: str, staging: str) -> int:
    """Mira el dominio público como un navegador. Avisa y no falla: puede ser DNS, la CDN o la red."""
    try:
        pedido = urllib.request.Request(url, headers={"User-Agent": NAVEGADOR})  # noqa: S310  # URL del despliegue
        with urllib.request.urlopen(pedido, timeout=10) as respuesta:  # noqa: S310  # URL del despliegue
            robots = respuesta.headers.get("x-robots-tag", "").strip()
            sha = respuesta.headers.get("x-commit-sha", "").strip()
            _decir(f"Prueba de humo pública: status={respuesta.status}, sha={sha}")
    except Exception as e:
        _decir(f"⚠️ AVISO: La prueba de humo por el dominio público falló: {e}")
        _decir("El servicio local está sano: esto no bloquea el deploy.")
        return 0
    if _es_staging(staging) and "noindex" not in robots.lower():
        _decir(f'⚠️ AVISO: En staging x-robots-tag no contiene noindex (header: "{robots}")')
    return 0


COMANDOS: dict[str, tuple[Callable[..., int], int]] = {
    "importar": (importar, 0),
    "sitio": (sitio, 2),
    "salud": (salud, 2),
    "humo": (humo, 2),
}


def main(argumentos: list[str]) -> int:
    comando, cantidad = COMANDOS.get(argumentos[0] if argumentos else "", (None, 0))
    if comando is None or len(argumentos) - 1 != cantidad:
        sys.stderr.write(__doc__ or "")
        return 64
    return comando(*argumentos[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
