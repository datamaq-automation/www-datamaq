# SPDX-License-Identifier: AGPL-3.0-or-later
"""Genera las og:image raster (1200×630) en static/og/ a partir de las fuentes SVG y WebP.

Facebook, LinkedIn, X y WhatsApp no renderizan SVG en og:image, y el soporte de WebP
es irregular (LinkedIn y algunos clientes de WhatsApp). Por eso:

- ``static/media/<nombre>.svg`` usada como og_image en data/ → ``static/og/<nombre>.png``,
  la misma ilustración centrada sobre fondo blanco, sin cambios de diseño
  (render con Chrome headless).
- ``static/og-default.webp`` y ``static/media/cursos/og-*.webp`` → ``static/og/<nombre>.jpg``
  (ffmpeg).

La plantilla mapea cada og_image a su raster con el filtro ``og_raster``
(src/infrastructure/fastapi/utils/seo.py). Los archivos generados se commitean: el
servidor no necesita Chrome ni ffmpeg.

Uso: ``python3 scripts/build_og_images.py`` desde la raíz del repo. Requiere
``google-chrome`` (o ``chromium``) y ``ffmpeg`` en el PATH.
"""

from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ANCHO = 1200
ALTO = 630
SALIDA = Path("static") / "og"
_OG_IMAGE_RE = re.compile(r'^\s*og_image:\s*["\']?(/static/[^"\'\s]+\.svg)["\']?\s*$', re.MULTILINE)

_HTML = """<!doctype html><html><head><meta charset="utf-8"><style>
html,body{{margin:0;width:{ancho}px;height:{alto}px;background:#ffffff;display:flex;
align-items:center;justify-content:center;overflow:hidden}}
img{{width:{ancho_img}px;height:{alto_img}px;object-fit:contain}}
</style></head><body><img src="{src}"></body></html>"""


def svgs_usadas_como_og(data_dir: Path) -> list[Path]:
    """SVG de static/ que algún YAML de data/ usa como og_image."""
    rutas: set[str] = set()
    for yaml_path in data_dir.rglob("*.yaml"):
        rutas.update(_OG_IMAGE_RE.findall(yaml_path.read_text(encoding="utf-8")))
    return sorted(Path(ruta.lstrip("/")) for ruta in rutas)


def webps_og() -> list[Path]:
    """Fuentes WebP de og:image: la imagen por defecto y las de cursos."""
    return [Path("static") / "og-default.webp", *sorted((Path("static") / "media" / "cursos").glob("og-*.webp"))]


def _chrome() -> str:
    for nombre in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        ruta = shutil.which(nombre)
        if ruta:
            return ruta
    raise SystemExit("Falta google-chrome o chromium en el PATH")


def svg_a_png(svg: Path, destino: Path, chrome: str) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        html = Path(tmp) / "og.html"
        html.write_text(
            _HTML.format(ancho=ANCHO, alto=ALTO, ancho_img=ANCHO - 120, alto_img=ALTO - 70, src=svg.resolve().as_uri()),
            encoding="utf-8",
        )
        subprocess.run(
            [
                chrome,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--hide-scrollbars",
                f"--window-size={ANCHO},{ALTO}",
                f"--screenshot={destino.resolve()}",
                html.as_uri(),
            ],
            check=True,
            capture_output=True,
            timeout=120,
        )


def webp_a_jpg(webp: Path, destino: Path) -> None:
    # Escala y rellena a 1200×630 por si alguna fuente no tiene ese tamaño.
    filtro = (
        f"scale={ANCHO}:{ALTO}:force_original_aspect_ratio=decrease,pad={ANCHO}:{ALTO}:(ow-iw)/2:(oh-ih)/2:color=white"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", str(webp), "-vf", filtro, "-q:v", "3", str(destino)],
        check=True,
        timeout=120,
    )


def main() -> int:
    SALIDA.mkdir(parents=True, exist_ok=True)
    chrome = _chrome()
    if not shutil.which("ffmpeg"):
        raise SystemExit("Falta ffmpeg en el PATH")
    generados: list[Path] = []
    for svg in svgs_usadas_como_og(Path("data")):
        destino = SALIDA / f"{svg.stem}.png"
        svg_a_png(svg, destino, chrome)
        generados.append(destino)
    for webp in webps_og():
        destino = SALIDA / f"{webp.stem}.jpg"
        webp_a_jpg(webp, destino)
        generados.append(destino)
    for ruta in generados:
        print(f"{ruta} ({ruta.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
