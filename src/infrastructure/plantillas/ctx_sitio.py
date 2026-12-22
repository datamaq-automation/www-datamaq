"""src/infrastructure/plantillas/ctx_sitio.py — Contextos de páginas principales, legales y errores."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from typing import Any, cast

from src.adapters.content.presenters.presentador import present_contenido
from src.adapters.seo.presenters.presentador import resolver_titulo_y_descripcion
from src.application.content.dtos.content_dto import ContenidoModel
from src.application.content.use_cases.data_service import DataService
from src.infrastructure.plantillas.urls_seo import canonical_url
from src.infrastructure.settings import config


def canonica_ruta(ruta: str) -> str:
    """Calcula la URL canónica a partir de una ruta relativa del sitio."""
    ruta_norm = ruta if ruta.startswith("/") else f"/{ruta}"
    return canonical_url(f"{config.BASE_URL.rstrip('/')}{ruta_norm}")


def contexto_home(contenido: ContenidoModel, service: DataService) -> tuple[str, dict[str, Any]]:
    """Contexto de la página principal `/`."""
    presented = present_contenido(contenido)
    seo: dict[str, Any] = {
        **presented["seo"],
        "canonical_url": canonica_ruta("/"),
        "og_image_width": 1200,
        "og_image_height": 630,
    }
    return "index.html", {
        "brand": presented["brand"],
        "content": presented["content"],
        "seo": seo,
        "footer": presented.get("footer"),
        "casos": service.get_casos(),
        "guias": service.get_guias(),
        "cursos": service.get_cursos(),
        "planes": service.get_planes(),
    }


def contexto_contacto(contenido: ContenidoModel) -> tuple[str, dict[str, Any]]:
    """Contexto de `/contact`."""
    presented = present_contenido(contenido)
    brand_data = presented["brand"]
    content_data = presented["content"]
    contact_data = content_data["contact"]
    titulo_seo, descripcion_seo = resolver_titulo_y_descripcion(
        titulo=contact_data["title"],
        descripcion=contact_data["subtitle"],
        marca=brand_data["brandName"],
        seo_title=contact_data.get("seo_title"),
        meta_description=contact_data.get("meta_description"),
    )
    seo: dict[str, Any] = {
        **presented["seo"],
        "title": titulo_seo,
        "description": descripcion_seo,
        "canonical_url": canonica_ruta("/contact"),
        "og_image_width": 1200,
        "og_image_height": 630,
    }
    return "contact.html", {
        "brand": brand_data,
        "content": content_data,
        "seo": seo,
        "footer": presented.get("footer"),
        "contact_hero": {
            "title": f"{contact_data['title']} con {brand_data['brandName']}",
            "subtitle": contact_data["subtitle"],
        },
    }


def contexto_terminos(contenido: ContenidoModel) -> tuple[str, dict[str, Any]]:
    """Contexto de `/terminos-y-condiciones`."""
    presented = present_contenido(contenido)
    seo: dict[str, Any] = {
        **presented["seo"],
        "title": f"{presented['legal_pages']['terms']['title']} | {presented['brand']['brandName']}",
        "description": (
            f"Términos y condiciones de uso del sitio web de {presented['brand']['brandName']}, "
            "propiedad intelectual AGPL-3.0-or-later y alcances de contratación."
        ),
        "canonical_url": canonica_ruta("/terminos-y-condiciones"),
        "og_image_width": 1200,
        "og_image_height": 630,
    }
    return "terms.html", {
        "brand": presented["brand"],
        "content": presented["content"],
        "terms": presented["legal_pages"]["terms"],
        "cookie_banner": presented["content"]["cookie_banner"],
        "seo": seo,
        "footer": presented.get("footer"),
    }


def _con_reemplazos(valor: Any, reemplazos: list[dict[str, str]]) -> Any:
    """Copia de la página legal con los textos propios del modo chat."""
    if isinstance(valor, str):
        for cambio in reemplazos:
            valor = valor.replace(cambio["buscar"], cambio["reemplazar"])
        return valor
    if isinstance(valor, list):
        return [_con_reemplazos(v, reemplazos) for v in cast(list[Any], valor)]
    if isinstance(valor, dict):
        return {k: _con_reemplazos(v, reemplazos) for k, v in cast(dict[str, Any], valor).items()}
    return valor


def contexto_privacidad(contenido: ContenidoModel) -> tuple[str, dict[str, Any]] | None:
    """Contexto de `/privacidad`."""
    presented = present_contenido(contenido)
    privacy = presented["legal_pages"].get("privacy")
    if not privacy:
        return None
    if config.chat_reemplaza_whatsapp():
        privacy = _con_reemplazos(
            privacy, DataService(data_dir=str(config.DATA_DIR)).get_canal_contacto()["privacidad"]
        )
    seo: dict[str, Any] = {
        **presented["seo"],
        "title": f"{privacy['title']} | {presented['brand']['brandName']}",
        "description": (
            f"Política de privacidad de {presented['brand']['brandName']}: "
            "qué datos personales recibe el sitio, para qué se usan, cuánto se conservan y cómo ejercer tus derechos."
        ),
        "canonical_url": canonica_ruta("/privacidad"),
        "og_image_width": 1200,
        "og_image_height": 630,
    }
    return "terms.html", {
        "brand": presented["brand"],
        "content": presented["content"],
        "terms": privacy,
        "page_name": "Política de privacidad",
        "cookie_banner": presented["content"]["cookie_banner"],
        "seo": seo,
        "footer": presented.get("footer"),
    }


def contexto_error_404(contenido: ContenidoModel) -> tuple[str, dict[str, Any]]:
    """Contexto de `/404.html`."""
    presented = present_contenido(contenido)
    return "404.html", {
        "brand": presented["brand"],
        "content": presented["content"],
        "seo": {
            "title": f"Página no encontrada | {presented['brand']['brandName']}",
            "description": "La página solicitada no existe.",
            "canonical_url": canonica_ruta("/404.html"),
            "site_name": presented["brand"]["brandName"],
            "og_image": presented["seo"]["og_image"],
            "og_image_width": 1200,
            "og_image_height": 630,
        },
        "footer": presented.get("footer"),
        "page_robots": "noindex,follow",
    }


def contexto_error_500(contenido: ContenidoModel) -> tuple[str, dict[str, Any]]:
    """Contexto de `/500.html`."""
    presented = present_contenido(contenido)
    return "500.html", {
        "brand": presented["brand"],
        "content": presented["content"],
        "seo": {
            "title": f"Inconveniente en el Servidor | {presented['brand']['brandName']}",
            "description": (
                "Estamos trabajando para resolver un inconveniente técnico. Podés contactarnos directamente por WhatsApp."
            ),
            "canonical_url": canonica_ruta("/500.html"),
            "site_name": presented["brand"]["brandName"],
            "og_image": presented["seo"]["og_image"],
            "og_image_width": 1200,
            "og_image_height": 630,
        },
        "footer": presented.get("footer"),
        "page_robots": "noindex,nofollow",
    }
