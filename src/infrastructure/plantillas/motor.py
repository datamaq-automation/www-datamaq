"""src/infrastructure/plantillas/motor.py — Motor Jinja2 centralizado y acceso a public/."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import hashlib
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

from src.application.seo.dtos.landing_dto import FormularioModel
from src.domain.chat.entities import LINEAS
from src.infrastructure.composicion.content import crear_data_service
from src.infrastructure.plantillas.urls_seo import canonical_url, con_version, og_raster, url_absoluta
from src.infrastructure.settings import config
from src.infrastructure.settings.logger import setup_logger

logger = setup_logger(config.LOGGER_NAME, debug=config.DEBUG)

_STATIC_VERSION_TTL_SECONDS = 60
_static_version_cache: tuple[float, str] | None = None

_RUTAS_ESTATICAS: dict[str, str] = {
    "root": "/",
    "listado_cursos": "/cursos",
    "listado_casos": "/casos",
    "listado_guias": "/guias",
    "submit_contact": "/api/v1/contact",
}


def _hash_static_tree() -> str:
    """Calcula un hash SHA-256 del contenido y rutas de la carpeta static/."""
    digest = hashlib.sha256()
    for root, dirs, files in os.walk(config.STATIC_DIR):
        dirs.sort()
        for name in sorted(files):
            rel_path = os.path.join(root, name)
            digest.update(rel_path.encode("utf-8"))
            try:
                with open(rel_path, "rb") as handle:
                    digest.update(handle.read())
            except OSError:
                continue
    return digest.hexdigest()[:12]


def get_static_version() -> str:
    """Versión de cache-busting: timestamp en DEBUG, hash de contenido en prod."""
    global _static_version_cache
    if config.DEBUG:
        return str(int(time.time()))
    now = time.monotonic()
    if _static_version_cache is None or (now - _static_version_cache[0]) > _STATIC_VERSION_TTL_SECONDS:
        try:
            digest = _hash_static_tree()
        except Exception as exc:
            logger.warning("No se pudo hashear static/. Error: %s. Usando timestamp.", exc)
            digest = str(int(time.time()))
        _static_version_cache = (now, digest)
    return _static_version_cache[1]


def url_para(nombre: str, **params: Any) -> str:
    """Resuelve rutas nombradas usadas por plantillas sin depender de Request."""
    if nombre == "static":
        path = str(params.get("path", "")).lstrip("/")
        return f"/static/{path}"
    if nombre == "detalle_curso":
        return f"/cursos/{params['curso_slug']}"
    if nombre == "detalle_caso":
        return f"/casos/{params['caso_slug']}"
    if nombre == "detalle_guia":
        return f"/guias/{params['guia_slug']}"
    if nombre == "detalle_instructor":
        return f"/cursos/instructor/{params['instructor_id']}"
    if nombre == "vista_leccion":
        return f"/cursos/{params['curso_slug']}/{params['leccion_slug']}"
    if nombre in _RUTAS_ESTATICAS:
        return _RUTAS_ESTATICAS[nombre]
    raise ValueError(f"Ruta desconocida en url_para: {nombre}")


# Puntos de entrada: su `<script src>` ya lleva versión y ningún módulo los importa.
_ENTRADAS_JS = ("static/js/app.js", "static/js/cursos/arranque.js", "static/js/preview-telemetry.js")


def mapa_de_modulos() -> dict[str, str]:
    """Import map: cada módulo importable de static/js con su `?v=<hash>`.

    Los `import` relativos no llevan versión y se cachean horas: tras un despliegue, un visitante
    combinaba HTML nuevo con módulos viejos.
    """
    modulos = (a.as_posix() for a in Path(config.STATIC_DIR, "js").rglob("*.js"))
    rutas = sorted(f"/{m}" for m in modulos if m not in _ENTRADAS_JS)
    return {ruta: con_version(ruta) for ruta in rutas}


def textos_formulario(propios: dict[str, Any] | None) -> dict[str, Any]:
    """Todos los campos del formulario de una pantalla: los que la página no define quedan vacíos."""
    return {**FormularioModel().model_dump(), **(propios or {})}


def crear_entorno(templates_dir: str | Path | None = None, data_dir: str | Path | None = None) -> Environment:
    """Construye el entorno Jinja2 único para renderizado de plantillas."""
    dir_plantillas = str(templates_dir or config.TEMPLATES_DIR)
    env = Environment(
        loader=FileSystemLoader(dir_plantillas),
        autoescape=select_autoescape(["html", "xml"]),
        trim_blocks=True,
        lstrip_blocks=True,
        undefined=StrictUndefined,
    )
    data_service = crear_data_service(data_dir)
    tarjetas_og = data_service.get_tarjetas_og().tarjetas

    def filtro_tarjeta_og(url: str) -> Any:
        return tarjetas_og.get(urlsplit(url).path)

    env.filters["tarjeta_og"] = filtro_tarjeta_og
    env.filters["canonica"] = canonical_url
    env.filters["absoluta"] = url_absoluta
    env.filters["og_raster"] = og_raster
    env.filters["con_version"] = con_version

    env.globals["static_version"] = get_static_version
    env.globals["mapa_de_modulos"] = mapa_de_modulos
    env.globals["config"] = config
    env.globals["canal_contacto"] = data_service.get_canal_contacto()
    env.globals["chat_lineas"] = [linea.titulo for linea in LINEAS]
    env.globals["settings"] = config
    env.globals["textos_formulario"] = textos_formulario
    env.globals["year"] = datetime.now().year
    env.globals["commit_sha"] = config.GIT_COMMIT_SHA
    env.globals["url_para"] = url_para
    env.globals["url_for"] = url_para
    return env


_entorno: Environment | None = None


def obtener_entorno() -> Environment:
    """Retorna el entorno Jinja2 singleton de la aplicación."""
    global _entorno
    if _entorno is None:
        _entorno = crear_entorno()
    return _entorno


def renderizar(plantilla: str, contexto: dict[str, Any]) -> str:
    """Renderiza una plantilla Jinja2 con el contexto provisto."""
    html = obtener_entorno().get_template(plantilla).render(**contexto)
    return _con_textos_de_chat(html) if config.chat_reemplaza_whatsapp() else html


def _con_textos_de_chat(html: str) -> str:
    """En modo chat, los textos junto a los botones dejan de nombrar WhatsApp (data/config/canal_contacto.yaml)."""
    for cambio in crear_data_service().get_canal_contacto()["paginas"]:
        html = html.replace(cambio["buscar"], cambio["reemplazar"])
    return html


def ruta_archivo_publico(ruta_web: str, public_dir: str | Path | None = None) -> Path:
    """Mapea una ruta web (ej. '/casos/foo') a su archivo dentro de public/."""
    base = Path(public_dir or config.PUBLIC_DIR)
    limpia = ruta_web.split("?", 1)[0].strip()
    if limpia in ("", "/"):
        return base / "index.html"
    rel = limpia.lstrip("/")
    if rel.endswith((".html", ".xml", ".txt")):
        return base / rel
    return base / rel / "index.html"


def leer_pagina_publica(ruta_web: str, public_dir: str | Path | None = None) -> str | None:
    """Lee el HTML/XML pre-generado en public/ si existe; si no, retorna None."""
    archivo = ruta_archivo_publico(ruta_web, public_dir=public_dir)
    if not archivo.is_file():
        return None
    return archivo.read_text(encoding="utf-8")
