"""tests/unit/soporte/sitemap_datos.py — Rutas que el sitemap debe publicar, calculadas desde data/."""

from pathlib import Path

import yaml

from src.infrastructure.fastapi.dependencies import get_cursos_service, get_geografia, get_industrias
from src.infrastructure.settings.config import config

# Páginas fijas, sin una entrada propia en data/.
PAGINAS_FIJAS: tuple[str, ...] = (
    "/",
    "/contact",
    "/terminos-y-condiciones",
    "/privacidad",
    "/cursos",
    "/casos",
    "/guias",
)


def rutas_del_sitemap() -> set[str]:
    """Una ruta nueva en data/ aparece acá sola: ningún test tiene que actualizar un número."""
    datos = get_cursos_service()
    landings = yaml.safe_load((Path(config.DATA_DIR) / "content" / "landings.yaml").read_text(encoding="utf-8"))
    rutas: set[str] = set(PAGINAS_FIJAS)
    rutas.update(f"/landing/{campania['slug']}" for campania in landings.values())
    for provincia, municipios in get_geografia().get("localidades", {}).items():
        rutas.add(f"/{provincia}")
        for municipio, localidades in municipios.items():
            rutas.add(f"/{provincia}/{municipio}")
            rutas.update(f"/{provincia}/{municipio}/{localidad}" for localidad in localidades)
    rutas.update(f"/industria/{clave}" for clave in get_industrias().industrias)
    rutas.update(f"/cursos/{curso.slug}" for curso in datos.get_cursos_publicos())
    rutas.update(f"/cursos/instructor/{clave}" for clave in datos.get_instructores_dict())
    rutas.update(f"/casos/{caso.slug}" for caso in datos.get_casos())
    rutas.update(f"/guias/{guia.slug}" for guia in datos.get_guias())
    return rutas
