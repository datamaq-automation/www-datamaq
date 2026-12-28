"""src/adapters/seo/presenters/presentador.py"""

# SPDX-License-Identifier: AGPL-3.0-or-later
from datetime import UTC

from src.application.content.dtos.datos_dto import Geografia
from src.application.seo.dtos.seo_dto import PlantillaGeoModel, RobotsModel, SecurityTxtModel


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


def seo_de_plantilla(textos: dict[str, str], *, canonical: str, site_name: str, og_image: str) -> dict[str, object]:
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


def nombre_geo(geografia: Geografia, tipo: str, slug: str) -> str:
    """Nombre para mostrar de una provincia o municipio (`tipo`: "provincias" o "municipios").

    Sale de `nombres` en data/meta/geografia.yaml. Si falta, se arma desde el slug.
    """
    nombres = geografia.get("nombres", {}).get(tipo, {})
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
