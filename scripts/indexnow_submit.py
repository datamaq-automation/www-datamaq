#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Envía URLs de datamaq.com.ar a IndexNow (Bing y Yandex). Uso manual (issue #261).

No corre en CD: el envío se dispara a mano después de publicar. Por defecto es un dry-run
(no hace ninguna llamada de red); el envío real exige `--enviar`.

Ejemplos:
  python3 scripts/indexnow_submit.py https://datamaq.com.ar/landing/control-demanda
  python3 scripts/indexnow_submit.py --desde-sitemap --desde-fecha 2026-12-20
  python3 scripts/indexnow_submit.py --desde-sitemap --desde-fecha 2026-12-20 --enviar

La clave sale de data/config/indexnow.yaml, la misma que sirve la app en /<clave>.txt.
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import date
from pathlib import Path
from typing import Any, cast
from urllib.parse import urlsplit

import yaml  # type: ignore

RAIZ_REPO: Path = Path(__file__).resolve().parent.parent
RUTA_CLAVE: Path = RAIZ_REPO / "data" / "config" / "indexnow.yaml"
HOST: str = "datamaq.com.ar"
ENDPOINT: str = "https://api.indexnow.org/indexnow"
SITEMAP_URL: str = f"https://{HOST}/sitemap.xml"
LIMITE_URLS: int = 10_000
NS_SITEMAP: str = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
TIMEOUT_SEGUNDOS: float = 30.0
CODIGOS_OK: frozenset[int] = frozenset({200, 202})


def cargar_clave(ruta: Path = RUTA_CLAVE) -> str:
    """Lee la clave de data/config/indexnow.yaml. Debe ser 32 caracteres hexadecimales."""
    with open(ruta, encoding="utf-8") as f:
        datos: object = yaml.safe_load(f)
    clave: object = cast(dict[str, object], datos).get("key") if isinstance(datos, dict) else None
    if not isinstance(clave, str) or len(clave) != 32 or any(c not in "0123456789abcdef" for c in clave):
        raise ValueError(f"Clave de IndexNow inválida en {ruta}: se espera 32 caracteres hexadecimales.")
    return clave


def validar_urls(urls: list[str]) -> list[str]:
    """Exige https y el host de datamaq.com.ar. Quita duplicados conservando el orden."""
    ajenas: list[str] = []
    vistas: dict[str, None] = {}
    for url in urls:
        partes = urlsplit(url)
        if partes.scheme != "https" or partes.hostname != HOST:
            ajenas.append(url)
            continue
        vistas[url] = None
    if ajenas:
        raise ValueError(f"URLs fuera de https://{HOST}: {', '.join(ajenas)}")
    return list(vistas)


def urls_desde_sitemap(xml_texto: str, desde: date) -> list[str]:
    """Las <loc> con <lastmod> igual o posterior a `desde`. Sin lastmod, la URL no entra."""
    # El sitemap es nuestro (HTTPS a datamaq.com.ar) y el script es de uso manual: parseo estándar.
    raiz = ET.fromstring(xml_texto)  # noqa: S314
    urls: list[str] = []
    for entrada in raiz.findall(f"{NS_SITEMAP}url"):
        loc = entrada.findtext(f"{NS_SITEMAP}loc")
        lastmod = entrada.findtext(f"{NS_SITEMAP}lastmod")
        if not loc or not lastmod:
            continue
        try:
            fecha_modificacion = date.fromisoformat(lastmod.strip()[:10])
        except ValueError:
            continue
        if fecha_modificacion >= desde:
            urls.append(loc.strip())
    return urls


def construir_payload(urls: list[str], clave: str) -> dict[str, Any]:
    """Cuerpo del POST según el protocolo IndexNow."""
    if len(urls) > LIMITE_URLS:
        raise ValueError(f"IndexNow acepta hasta {LIMITE_URLS} URLs por envío; hay {len(urls)}.")
    return {
        "host": HOST,
        "key": clave,
        "keyLocation": f"https://{HOST}/{clave}.txt",
        "urlList": urls,
    }


def descargar_sitemap(url: str) -> str:
    with urllib.request.urlopen(url, timeout=TIMEOUT_SEGUNDOS) as respuesta:
        contenido: bytes = respuesta.read()
    return contenido.decode("utf-8")


def enviar(payload: dict[str, Any]) -> int:
    """Un único POST, sin reintentos. Devuelve el código HTTP (también los de error)."""
    cuerpo = json.dumps(payload).encode("utf-8")
    pedido = urllib.request.Request(
        ENDPOINT,
        data=cuerpo,
        headers={"Content-Type": "application/json; charset=utf-8"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(pedido, timeout=TIMEOUT_SEGUNDOS) as respuesta:
            codigo: int = respuesta.status
            return codigo
    except urllib.error.HTTPError as error:
        return error.code


def _parsear(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Envía URLs de datamaq.com.ar a IndexNow (dry-run por defecto).")
    parser.add_argument("urls", nargs="*", help="URLs https://datamaq.com.ar/... a enviar.")
    parser.add_argument("--desde-sitemap", action="store_true", help="Tomar las URLs del sitemap.")
    parser.add_argument("--desde-fecha", help="YYYY-MM-DD: con --desde-sitemap, lastmod igual o posterior.")
    parser.add_argument("--sitemap-url", default=SITEMAP_URL)
    parser.add_argument("--dry-run", action="store_true", help="Solo muestra lo que se enviaría (es el default).")
    parser.add_argument("--enviar", action="store_true", help="Envía de verdad con un único POST.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parsear(argv)
    if args.enviar and args.dry_run:
        print("--enviar y --dry-run son excluyentes.", file=sys.stderr)
        return 2
    if args.desde_sitemap and args.urls:
        print("Pasá URLs o --desde-sitemap, no ambos.", file=sys.stderr)
        return 2
    if args.desde_sitemap and not args.desde_fecha:
        print("--desde-sitemap exige --desde-fecha YYYY-MM-DD (evita enviar todo el sitio).", file=sys.stderr)
        return 2
    if not args.desde_sitemap and not args.urls:
        print("Indicá URLs o --desde-sitemap --desde-fecha YYYY-MM-DD.", file=sys.stderr)
        return 2

    try:
        clave = cargar_clave()
        if args.desde_sitemap:
            desde = date.fromisoformat(args.desde_fecha)
            urls = urls_desde_sitemap(descargar_sitemap(args.sitemap_url), desde)
        else:
            urls = list(args.urls)
        urls = validar_urls(urls)
        if not urls:
            print("Nada que enviar: no hay URLs para el criterio indicado.")
            return 0
        payload = construir_payload(urls, clave)
    except (ValueError, OSError, ET.ParseError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2

    if not args.enviar:
        print(f"Dry-run: {len(urls)} URL(s) para {ENDPOINT} (nada se envió).")
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    try:
        codigo = enviar(payload)
    except OSError as error:
        print(f"Error de red: {error}", file=sys.stderr)
        return 1
    print(f"IndexNow respondió HTTP {codigo} para {len(urls)} URL(s).")
    return 0 if codigo in CODIGOS_OK else 1


if __name__ == "__main__":
    raise SystemExit(main())
