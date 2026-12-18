"""src/adapters/presenters/content_presenter.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from datetime import UTC
from pathlib import Path
from typing import Any

from src.application.content.content_dto import (
    CasoModel,
    ContenidoModel,
    GuiaModel,
)
from src.application.lms.course_dto import CourseModel
from src.application.seo.seo_dto import PlantillaGeoModel, RobotsModel, SecurityTxtModel


def present_contenido(contenido: ContenidoModel) -> dict[str, Any]:
    """Prepara el modelo de contenido general para su presentación, inyectando CTAs dinámicos."""
    data = contenido.model_dump()
    if "content" in data and "services" in data["content"] and "cards" in data["content"]["services"]:
        for card in data["content"]["services"]["cards"]:
            if not card.get("cta") and card.get("title"):
                # Usar la primera palabra del título como fallback (mejor que nada),
                # pero lo correcto es definir cta explícito en home_sections.yaml
                first_word = card["title"].split(" ")[0].rstrip(",")
                card["cta"] = f"Consultá por {first_word}"
    return data


def present_course(course: CourseModel) -> dict[str, Any]:
    """Prepara un curso para su presentación, inyectando og_image y dimensiones por defecto si faltan."""
    data = course.model_dump()
    if not data.get("og_image"):
        slug = data.get("slug")
        candidatas = (f"/static/og/og-{slug}.jpg", f"/static/media/cursos/og-{slug}.webp") if slug else ()
        data["og_image"] = next(
            (ruta for ruta in candidatas if Path(ruta.lstrip("/")).is_file()),
            "/static/og/og-default.jpg",
        )
    # Definir dimensiones OG estándar si no están presentes
    if not data.get("og_image_width"):
        data["og_image_width"] = 1200
    if not data.get("og_image_height"):
        data["og_image_height"] = 630
    return data


def present_caso(caso: CasoModel) -> dict[str, Any]:
    """Prepara un caso para su presentación, inyectando og_image por defecto si falta."""
    data = caso.model_dump()
    if not data.get("og_image"):
        data["og_image"] = "/static/og-default.webp"
    return data


def present_guia(guia: GuiaModel) -> dict[str, Any]:
    """Prepara una guía técnica para su presentación, inyectando og_image por defecto si falta."""
    data = guia.model_dump()
    if not data.get("og_image"):
        data["og_image"] = "/static/og-default.webp"
    return data


def resolver_titulo_y_descripcion(
    *,
    titulo: str,
    descripcion: str,
    marca: str,
    seo_title: str | None = None,
    meta_description: str | None = None,
) -> tuple[str, str]:
    """Devuelve (title, meta description) de una página.

    `seo_title` y `meta_description` vienen de data/ y permiten un snippet más corto
    que el H1 o el subtítulo. Si faltan o están vacíos, se usa `"<titulo> | <marca>"`
    y la descripción visible, así el snippet no cambia hasta que se carguen.
    """
    title = seo_title.strip() if seo_title and seo_title.strip() else f"{titulo} | {marca}"
    description = meta_description.strip() if meta_description and meta_description.strip() else descripcion
    return title, description


def renderizar_plantilla_geo(plantilla: PlantillaGeoModel, slug: str = "", **valores: str) -> dict[str, str]:
    """Completa los cuatro textos de una plantilla geo/industria con los valores dados.

    Si `slug` tiene sobreescrituras en `title_por_slug`, `encabezado_por_slug`,
    `bajada_por_slug` o `description_por_slug`, se aplican esas en lugar de la plantilla general.
    """
    title = plantilla.title_por_slug.get(slug, plantilla.title)
    encabezado = plantilla.encabezado_por_slug.get(slug, plantilla.encabezado)
    bajada = plantilla.bajada_por_slug.get(slug, plantilla.bajada)
    description = plantilla.description_por_slug.get(slug, plantilla.description)
    return {
        "title": title.format(**valores),
        "description": description.format(**valores),
        "encabezado": encabezado.format(**valores),
        "bajada": bajada.format(**valores),
    }


def seo_de_plantilla(textos: dict[str, str], *, canonical: str, site_name: str, og_image: str) -> dict[str, Any]:
    """Arma el bloque `seo` de una página generada a partir de sus textos de plantilla."""
    return {
        "title": textos["title"],
        "description": textos["description"],
        "canonical_url": canonical,
        "site_name": site_name,
        "og_image": og_image,
        "og_image_width": 1200,
        "og_image_height": 630,
    }


def nombre_geo(geografia: dict[str, Any], tipo: str, slug: str) -> str:
    """Nombre para mostrar de una provincia o municipio (`tipo`: "provincias" o "municipios").

    Sale de `nombres` en data/meta/geografia.yaml. Si falta, se arma desde el slug.
    """
    nombres: dict[str, Any] = geografia.get("nombres", {}).get(tipo, {})
    nombre = nombres.get(slug)
    return str(nombre) if nombre else slug.replace("-", " ").title()


def localidad_y_municipio(localidad: str, municipio: str) -> str:
    """ "Garín, Escobar", o solo "Tigre" cuando la localidad se llama igual que su municipio."""
    return localidad if localidad == municipio else f"{localidad}, {municipio}"


def renderizar_robots(robots: RobotsModel, sitemap_url: str) -> str:
    """Texto de robots.txt: un bloque por grupo, Disallow antes que `Allow: /`."""
    bloques: list[str] = []
    for grupo in robots.grupos:
        lineas: list[str] = [f"# {grupo.nombre}"]
        lineas += [f"User-agent: {agente}" for agente in grupo.user_agents]
        lineas += [f"Disallow: {ruta}" for ruta in [*robots.disallow_comun, *grupo.disallow]]
        lineas.append("Allow: /")
        bloques.append("\n".join(lineas))
    bloques.append(f"Sitemap: {sitemap_url}")
    return "\n\n".join(bloques) + "\n"


def renderizar_security_txt(datos: SecurityTxtModel, canonical: str) -> str:
    """Texto de security.txt (RFC 9116): Contact y Expires obligatorios, Expires en UTC."""
    expires = datos.expires.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    lineas: list[str] = [f"Contact: {contacto}" for contacto in datos.contact]
    lineas.append(f"Expires: {expires}")
    if datos.preferred_languages:
        lineas.append(f"Preferred-Languages: {', '.join(datos.preferred_languages)}")
    lineas.append(f"Canonical: {canonical}")
    return "\n".join(lineas) + "\n"
