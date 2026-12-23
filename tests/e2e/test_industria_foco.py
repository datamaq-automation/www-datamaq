"""tests/e2e/test_industria_foco.py — /industria/grafica y /industria/papelera tienen contenido propio (issue #261).

Decisión: decisions/2026-12-10_foco-electronica-industrial-grafica-papelera.md (repo padre).
Antes eran casi duplicados de las otras páginas de industria (solo cambiaban 8 líneas del `<main>`)
y Google ya descartaba variantes como «Rastreada: actualmente sin indexar».

Métrica: de las líneas de texto del `<main>` de la página A, qué parte no aparece en la página B.
Tiene que ser al menos el 50 % frente a cualquier otra industria y frente a la otra del par.
"""

import json
import re
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app

FOCO = ("grafica", "papelera")
OTRAS = ("plastica", "metalurgica", "siderurgica", "cables", "energia")
LANDING = "/landing/electronica-industrial-grafica-papelera"
UMBRAL_PROPIO = 0.5
MAX_TITLE = 60
MAX_DESCRIPTION = 160


def _lineas_del_main(html: str) -> list[str]:
    """Líneas de texto visibles del `<main>`, sin scripts ni estilos, con espacios normalizados."""
    main = re.search(r"<main[^>]*>(.*?)</main>", html, re.S)
    assert main, "la página no tiene <main>"
    texto = re.sub(r"<(script|style)\b.*?</\1>", "", main.group(1), flags=re.S)
    texto = re.sub(r"<[^>]+>", "\n", texto)
    lineas = (re.sub(r"\s+", " ", linea).strip() for linea in texto.split("\n"))
    return [linea for linea in lineas if linea]


def _proporcion_propia(a: list[str], b: list[str]) -> float:
    """Fracción de las líneas de `a` que no están en `b`."""
    otras = set(b)
    return sum(1 for linea in a if linea not in otras) / len(a)


def _grupo(patron: str, html: str) -> str:
    """Primer grupo de `patron` en `html`, con los espacios normalizados."""
    hallado = re.search(patron, html, re.S)
    assert hallado, f"no se encontró {patron}"
    return re.sub(r"\s+", " ", hallado.group(1)).strip()


def _json_ld(html: str) -> list[dict[str, Any]]:
    bloques: list[dict[str, Any]] = []
    for crudo in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S):
        bloques.append(json.loads(crudo))
    return bloques


async def _paginas() -> dict[str, str]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        return {slug: (await ac.get(f"/industria/{slug}")).text for slug in (*FOCO, *OTRAS)}


@pytest.mark.asyncio  # type: ignore
async def test_el_texto_propio_es_al_menos_la_mitad_frente_a_cualquier_otra_industria() -> None:
    paginas = await _paginas()
    lineas = {slug: _lineas_del_main(html) for slug, html in paginas.items()}
    for slug in FOCO:
        for otra in (*OTRAS, *(f for f in FOCO if f != slug)):
            propia = _proporcion_propia(lineas[slug], lineas[otra])
            assert propia >= UMBRAL_PROPIO, f"/industria/{slug} vs /industria/{otra}: solo {propia:.0%} es propio"


@pytest.mark.asyncio  # type: ignore
async def test_cada_pagina_tiene_h1_title_y_description_propios() -> None:
    paginas = await _paginas()
    titulos = {slug: _grupo(r"<title>(.*?)</title>", html) for slug, html in paginas.items()}
    descripciones = {slug: _grupo(r"<meta name='description' content='(.*?)'>", html) for slug, html in paginas.items()}
    h1 = {slug: _grupo(r"<h1[^>]*>(.*?)</h1>", html) for slug, html in paginas.items()}
    for slug in FOCO:
        assert len(titulos[slug]) <= MAX_TITLE, titulos[slug]
        assert len(descripciones[slug]) <= MAX_DESCRIPTION, descripciones[slug]
        for otra in paginas:
            if otra != slug:
                assert titulos[slug] != titulos[otra]
                assert descripciones[slug] != descripciones[otra]
                assert h1[slug] != h1[otra]


@pytest.mark.asyncio  # type: ignore
async def test_las_dos_paginas_y_la_landing_se_enlazan_entre_si() -> None:
    paginas = await _paginas()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        landing = (await ac.get(LANDING)).text
    for slug in FOCO:
        assert f'href="{LANDING}"' in paginas[slug], f"/industria/{slug} no enlaza a la landing"
        assert f'href="/industria/{slug}"' in landing, f"la landing no enlaza a /industria/{slug}"
    assert 'href="/industria/papelera"' in paginas["grafica"]
    assert 'href="/industria/grafica"' in paginas["papelera"]


@pytest.mark.asyncio  # type: ignore
async def test_cubren_los_procesos_del_foco_y_sus_servicios() -> None:
    paginas = await _paginas()
    esperados: dict[str, tuple[str, ...]] = {
        "grafica": ("Offset", "Flexografía", "Hornos", "Guillotinas", "Troqueladoras"),
        "papelera": ("Corrugadoras", "Rebobinadoras", "Confeccionadoras"),
    }
    for slug, procesos in esperados.items():
        lineas = _lineas_del_main(paginas[slug])
        for proceso in procesos:
            assert any(linea.startswith(proceso) for linea in lineas), f"/industria/{slug}: falta {proceso}"
        for servicio in (
            "Retrofit y automatización",
            "Instalación y montaje",
            "maquinaria",
            "Reparación de electrónica",
        ):
            assert any(servicio in linea for linea in lineas), f"/industria/{slug}: falta el servicio {servicio}"


@pytest.mark.asyncio  # type: ignore
async def test_no_ofrece_visita_ni_incluye_metricas() -> None:
    """Decisión del foco: CTA de evaluación inicial en línea, sin visita; sin métricas ni casos no verificados."""
    paginas = await _paginas()
    for slug in FOCO:
        texto = " ".join(_lineas_del_main(paginas[slug])).lower()
        assert "visita" not in texto, f"/industria/{slug} ofrece una visita"
        assert "evaluación inicial es en línea" in texto
        assert not re.search(r"\d+\s?%\s", texto.replace("100% online", "")), f"/industria/{slug} tiene un porcentaje"


@pytest.mark.asyncio  # type: ignore
async def test_json_ld_tiene_un_service_con_area_servida_faq_y_breadcrumb() -> None:
    paginas = await _paginas()
    for slug in FOCO:
        bloques = _json_ld(paginas[slug])
        tipos = [b.get("@type") for b in bloques]
        assert tipos.count("Service") == 1, f"/industria/{slug}: {tipos}"
        assert "FAQPage" in tipos and "BreadcrumbList" in tipos, f"/industria/{slug}: {tipos}"
        servicio = next(b for b in bloques if b.get("@type") == "Service")
        assert "GBA Norte" in servicio["areaServed"]
        faq = next(b for b in bloques if b.get("@type") == "FAQPage")
        assert 3 <= len(faq["mainEntity"]) <= 4


async def _pagina(slug: str) -> str:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        return (await ac.get(f"/industria/{slug}")).text


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("slug", FOCO)  # type: ignore
async def test_todas_las_anclas_del_menu_existen_en_la_pagina(slug: str) -> None:
    """Un `href="#x"` del header sin `id="x"` en la página no hace nada: tiene que apuntar a la home."""
    html = await _pagina(slug)
    header = re.search(r"<header.*?</header>", html, re.S)
    assert header, "la página no tiene <header>"
    anclas = re.findall(r'href="#([^"]+)"', header.group(0))
    ids = set(re.findall(r'\bid="([^"]+)"', html))
    assert [a for a in anclas if a not in ids] == []
    assert 'href="/#servicios"' in header.group(0)


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("slug", FOCO)  # type: ignore
async def test_incluye_el_boton_flotante_de_whatsapp(slug: str) -> None:
    """`whatsapp_click` es la conversión principal de Ads: la página tiene que llevar el botón."""
    html = await _pagina(slug)
    assert "c-whatsapp-fab" in html


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("slug", FOCO)  # type: ignore
async def test_los_titulos_de_seccion_usan_el_estilo_del_sitio(slug: str) -> None:
    """Los `<h2>` de la página llevan el atributo con el que HomePage.css les da estilo."""
    html = await _pagina(slug)
    main = re.search(r"<main[^>]*>(.*?)</main>", html, re.S)
    assert main
    # El primero es el título del formulario, que va dentro de su tarjeta con estilo propio.
    h2 = re.findall(r"<h2\b[^>]*>", main.group(1))[1:]
    assert len(h2) >= 4
    assert [h for h in h2 if "c-home-section-title" not in h] == []
    assert [h for h in h2 if "data-v-236fef00" not in h] == []


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("slug", FOCO)  # type: ignore
async def test_el_formulario_usa_los_textos_de_la_industria(slug: str) -> None:
    html = await _pagina(slug)
    assert "Metalúrgica San Martín" not in html
    assert "Pirómetros" not in html
    assert "4 hornos" not in html
    assert "Máquina y problema" in html
    assert "Otra máquina o proceso" in html
    procesos = {"grafica": "Troqueladoras", "papelera": "Rebobinadoras"}[slug]
    assert f'<option value="{procesos}">' in html


@pytest.mark.asyncio  # type: ignore
async def test_la_faq_de_papelera_enlaza_a_la_pagina_grafica() -> None:
    html = await _pagina("papelera")
    assert '<a href="/industria/grafica">industria gráfica</a>' in html


@pytest.mark.asyncio  # type: ignore
async def test_el_formulario_de_la_landing_usa_las_maquinas_de_las_dos_industrias() -> None:
    """La landing de Ads ofrece las máquinas de las dos industrias, sin ejemplos de otra industria."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        html = (await ac.get(LANDING)).text
    assert 'value="Pirómetros / Temperatura PT100"' not in html
    assert "Metalúrgica San Martín" not in html
    assert '<option value="Troqueladoras">' in html and '<option value="Corrugadoras">' in html


LANDING_PAGINAS = (LANDING, "/industria/grafica", "/industria/papelera")


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("ruta", LANDING_PAGINAS)  # type: ignore
async def test_sin_iconos_de_fuente_que_la_pagina_no_carga(ruta: str) -> None:
    """La página no carga la CSS de Bootstrap Icons: un `<i class="bi …">` se ve como un cuadro vacío."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        html = (await ac.get(ruta)).text
    main = re.search(r"<main[^>]*>(.*?)</main>", html, re.S)
    assert main
    assert re.findall(r"<i\b[^>]*\bbi\b[^>]*>", main.group(1)) == []


@pytest.mark.asyncio  # type: ignore
async def test_la_landing_no_nombra_un_chatbot_que_no_existe() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        html = (await ac.get(LANDING)).text
    # El import map lista archivos, no es texto de la página.
    html = re.sub(r'<script type="importmap">.*?</script>', "", html, flags=re.S)
    assert "chatbot" not in html.lower()


@pytest.mark.asyncio  # type: ignore
async def test_la_landing_tiene_anclas_validas_y_enlaza_a_las_industrias() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        html = (await ac.get(LANDING)).text
    header = re.search(r"<header.*?</header>", html, re.S)
    assert header
    ids = set(re.findall(r'\bid="([^"]+)"', html))
    assert [a for a in re.findall(r'href="#([^"]+)"', header.group(0)) if a not in ids] == []
    assert 'id="faq"' in html
    main = re.search(r"<main[^>]*>(.*?)</main>", html, re.S)
    assert main
    for proceso, destino in (
        ("Offset", "grafica"),
        ("Troqueladoras", "grafica"),
        ("Corrugadoras", "papelera"),
        ("Confeccionadoras", "papelera"),
    ):
        assert re.search(rf'<a href="/industria/{destino}"[^>]*>{proceso}</a>', main.group(1)), proceso
    assert main.group(1).count('class="c-home-relacionado"') == 2


@pytest.mark.asyncio  # type: ignore
async def test_la_landing_no_repite_la_tarjeta_de_evaluacion() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        html = (await ac.get(LANDING)).text
    assert "Completar Formulario Online" not in html
    assert 'data-cta="inline-evaluacion-online"' not in html


@pytest.mark.asyncio  # type: ignore
async def test_la_landing_usa_mayuscula_inicial_en_los_titulos() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        html = (await ac.get(LANDING)).text
    titulos = [re.sub(r"<[^>]+>|\s+", " ", t).strip() for t in re.findall(r"<h[12]\b[^>]*>(.*?)</h[12]>", html, re.S)]
    assert titulos
    for titulo in titulos:
        mayusculas = [
            w
            for w in titulo.split()[1:]
            if w[:1].isupper() and not w.isupper() and w not in ("GBA", "Norte", "DataMaq")
        ]
        assert mayusculas == [], titulo


@pytest.mark.asyncio  # type: ignore
async def test_las_otras_landings_conservan_las_opciones_del_formulario_general() -> None:
    """Compatibilidad del lead: sin textos propios el formulario ofrece las opciones de siempre."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        html = (await ac.get("/landing/telemetria-industrial")).text
    assert 'value="Pirómetros / Temperatura PT100"' in html
