"""tests/unit/test_campaign_mapping.py — Tests de mapeo de campañas de WhatsApp (Issue #58).

Valida que las piezas de redes sociales (manifiesto, episodios 01 a 06, bio de Instagram)
y las campañas SEM principales estén correctamente mapeadas en CAMPAIGN_MAPPING
de static/js/modules/WhatsAppDynamicMessage.js, respetando las pautas de estilo
(tratamiento en usted, sin montos ni promesas de ahorro infundadas, sin claims prohibidos).
Incluye pruebas de comportamiento ejecutando buildDynamicWhatsAppMessage en Node.js.
"""

import json
import re
import subprocess
from pathlib import Path
from typing import cast
from urllib.parse import unquote

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
WHATSAPP_JS = REPO_ROOT / "static/js/modules/WhatsAppDynamicMessage.js"


def _extraer_campaign_mapping() -> dict[str, str]:
    """Extrae el objeto CAMPAIGN_MAPPING del archivo JavaScript."""
    contenido = WHATSAPP_JS.read_text(encoding="utf-8")
    match = re.search(r"export const CAMPAIGN_MAPPING\s*=\s*\{([^}]+)\};", contenido, re.DOTALL)
    assert match, "No se encontró el bloque 'export const CAMPAIGN_MAPPING' en WhatsAppDynamicMessage.js"

    bloque = match.group(1)
    mapping: dict[str, str] = {}
    for linea in bloque.splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("//"):
            continue
        par_match = re.match(r"['\"]([^'\"]+)['\"]\s*:\s*['\"]([^'\"]+)['\"],?", linea)
        if par_match:
            mapping[par_match.group(1)] = par_match.group(2)

    return mapping


def _ejecutar_build_dynamic_message_en_node(query_params: str) -> str:
    """Ejecuta buildDynamicWhatsAppMessage en Node.js emulando window.location.search."""
    script = f"""
import fs from 'node:fs';
const code = fs.readFileSync('{WHATSAPP_JS}', 'utf8')
  .replace("import {{ warn as logWarn }} from '../compartido/logger.js';", 'const logWarn = () => {{}};');
const dataUrl = 'data:text/javascript;base64,' + Buffer.from(code).toString('base64');
globalThis.window = {{ location: {{ search: '{query_params}' }} }};
globalThis.sessionStorage = {{ setItem: () => {{}}, getItem: () => null }};
const m = await import(dataUrl);
process.stdout.write(m.buildDynamicWhatsAppMessage());
"""
    res = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        capture_output=True,
        text=True,
        check=True,
    )
    return res.stdout.strip()


def test_campaign_mapping_esta_exportado() -> None:
    """Verifica que CAMPAIGN_MAPPING esté exportado para permitir reuso y testing."""
    contenido = WHATSAPP_JS.read_text(encoding="utf-8")
    assert "export const CAMPAIGN_MAPPING" in contenido


def test_claves_campaign_mapping_sin_guiones_bajos() -> None:
    """Verifica que ninguna clave en CAMPAIGN_MAPPING contenga guiones bajos (regla: solo guiones medios)."""
    mapping = _extraer_campaign_mapping()
    claves_con_guion_bajo = [clave for clave in mapping if "_" in clave]
    assert not claves_con_guion_bajo, (
        f"Claves con guiones bajos encontradas en CAMPAIGN_MAPPING: {claves_con_guion_bajo}"
    )


def test_piezas_redes_sociales_presentes() -> None:
    """Verifica que todas las piezas de la campaña de redes sociales (Issue #58) estén presentes."""
    mapping = _extraer_campaign_mapping()
    piezas_requeridas = [
        "manifiesto",
        "ep01-desempeno",
        "ep01",
        "ep02-medicion",
        "ep02",
        "ep03-degradacion",
        "ep03",
        "ep04-costo",
        "ep04",
        "ep05-control",
        "ep05",
        "ep06-criterio",
        "ep06",
        "bio-instagram",
    ]
    for pieza in piezas_requeridas:
        assert pieza in mapping, f"Falta la pieza de redes '{pieza}' en CAMPAIGN_MAPPING"


def test_campanas_sem_y_landings_presentes() -> None:
    """Verifica que las campañas SEM y landings técnicas sigan presentes con guiones medios."""
    mapping = _extraer_campaign_mapping()
    campanas_requeridas = [
        "calidad-energia",
        "telemetria-industrial",
        "retrofit-iot",
        "planos-electricos",
        "planos-electricos-b2b",
        "eficiencia-energetica",
    ]
    for campana in campanas_requeridas:
        assert campana in mapping, f"Falta la campaña SEM/landing '{campana}' en CAMPAIGN_MAPPING"
    assert "integracion-xubio" not in mapping, "integracion-xubio no debe estar en CAMPAIGN_MAPPING"


def test_mensajes_sin_claims_prohibidos() -> None:
    """Verifica que los mensajes de redes no contengan términos prohibidos ni tuteo."""
    mapping = _extraer_campaign_mapping()
    terminos_prohibidos = [
        "tiempo real",
        "100 % gratuita",
        "gratis",
        "24/48 hs",
        "en menos de 3 minutos",
        "ahorro garantizado",
        "mandanos",
        "te ",
        "tu planta",  # Tratamiento formal en usted: "su planta"
    ]

    piezas_redes = [
        "manifiesto",
        "ep01-desempeno",
        "ep02-medicion",
        "ep03-degradacion",
        "ep04-costo",
        "ep05-control",
        "ep06-criterio",
        "bio-instagram",
    ]

    for pieza in piezas_redes:
        mensaje = mapping[pieza].lower()
        for termino in terminos_prohibidos:
            assert termino not in mensaje, f"La pieza '{pieza}' contiene el término no permitido '{termino}'"


def test_mensajes_no_repiten_hola_y_longitud_valida() -> None:
    """Verifica que los valores de CAMPAIGN_MAPPING no comiencen con Hola (evita '¡Hola! ¡Hola...')."""
    mapping = _extraer_campaign_mapping()
    for clave, mensaje in mapping.items():
        assert not mensaje.lower().startswith("hola"), (
            f"El mensaje para '{clave}' no debe iniciar con 'Hola': {mensaje}"
        )
        assert not mensaje.lower().startswith("¡hola"), (
            f"El mensaje para '{clave}' no debe iniciar con '¡Hola': {mensaje}"
        )
        assert len(mensaje) <= 250, f"El mensaje para '{clave}' es demasiado largo ({len(mensaje)} chars): {mensaje}"


def test_comportamiento_build_dynamic_whatsapp_message() -> None:
    """Verifica mediante ejecución real en Node el comportamiento de normalización y fallbacks."""
    # 1. utm_campaign con guiones bajos resuelve a la clave con guiones medios
    msg_planos = _ejecutar_build_dynamic_message_en_node("?utm_campaign=planos_electricos_b2b")
    assert msg_planos.startswith("¡Hola! ")
    assert "Planos y Relevamientos Eléctricos" in msg_planos, f"Mensaje inesperado: {msg_planos}"

    # 2. utm_campaign en mayúsculas y guiones bajos normaliza y resuelve
    msg_ep03 = _ejecutar_build_dynamic_message_en_node("?utm_campaign=EP03_DEGRADACION")
    assert msg_ep03.startswith("¡Hola! ")
    assert "Episodio 3" in msg_ep03, f"Mensaje inesperado: {msg_ep03}"

    # 3. Campaña desconocida con utm_medium=social genera texto orgánico '¡Hola! Vi su publicación sobre ...'
    msg_social = _ejecutar_build_dynamic_message_en_node("?utm_campaign=campana_nueva_social&utm_medium=social")
    assert msg_social.startswith("¡Hola! ")
    assert "Vi su publicación sobre Campana Nueva Social" in msg_social, f"Mensaje inesperado: {msg_social}"

    # 4. Campaña desconocida sin social genera texto de anuncio '¡Hola! Vi el anuncio de ...'
    msg_anuncio = _ejecutar_build_dynamic_message_en_node("?utm_campaign=campana_desconocida_ads")
    assert msg_anuncio.startswith("¡Hola! ")
    assert "Vi el anuncio de Campana Desconocida Ads" in msg_anuncio, f"Mensaje inesperado: {msg_anuncio}"


def test_campanas_b2b_industriales_presentes() -> None:
    """Verifica que las opciones de servicios B2B del Épico #31 estén presentes en CAMPAIGN_MAPPING."""
    mapping = _extraer_campaign_mapping()
    claves_b2b = [
        "obras-montaje-tgbt",
        "auditoria-calidad-red-csc",
        "smartplus-transformadores-ti",
    ]
    for clave in claves_b2b:
        assert clave in mapping, f"Falta la clave B2B '{clave}' en CAMPAIGN_MAPPING"


def test_default_message_orientado_a_cotizacion_tecnica() -> None:
    """Verifica que el mensaje predeterminado esté orientado a cotización técnica profesional."""
    msg = _ejecutar_build_dynamic_message_en_node("")
    assert msg.startswith("¡Hola! ")
    assert "cotización técnica" in msg.lower()
    assert "datamaq.com.ar" in msg


def _hrefs_tras_actualizar(query_params: str, hrefs: list[str]) -> list[str]:
    """Ejecuta updateWhatsAppLinks en Node.js sobre enlaces simulados y devuelve sus href finales."""
    script = f"""
import fs from 'node:fs';
const code = fs.readFileSync('{WHATSAPP_JS}', 'utf8')
  .replace("import {{ warn as logWarn }} from '../compartido/logger.js';", 'const logWarn = () => {{}};');
const dataUrl = 'data:text/javascript;base64,' + Buffer.from(code).toString('base64');
globalThis.window = {{ location: {{ search: '{query_params}' }} }};
globalThis.sessionStorage = {{ setItem: () => {{}}, getItem: () => null }};
const links = {json.dumps(hrefs)}.map((href) => ({{
  href, getAttribute() {{ return this.href; }}, setAttribute(_, value) {{ this.href = value; }},
}}));
globalThis.document = {{ querySelectorAll: () => links }};
const m = await import(dataUrl);
m.updateWhatsAppLinks();
process.stdout.write(JSON.stringify(links.map((l) => l.href)));
"""
    res = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    return cast("list[str]", json.loads(res.stdout))


PROPIO = "https://wa.me/541156297160?text=Estuve%20leyendo%20la%20gu%C3%ADa"
SIN_TEXTO = ["https://wa.me/541156297160", "https://wa.me/541156297160?text="]


@pytest.mark.parametrize("query", ["", "?utm_term=algo"])
def test_sin_campana_conserva_el_mensaje_propio_de_la_pagina(query: str) -> None:
    propio, *sin_texto = _hrefs_tras_actualizar(query, [PROPIO, *SIN_TEXTO])

    assert propio == PROPIO
    for href in sin_texto:
        assert "text=%C2%A1Hola!%20Vi%20el%20sitio" in href


def test_con_campana_el_mensaje_de_atribucion_reemplaza_al_de_la_pagina() -> None:
    hrefs = _hrefs_tras_actualizar("?utm_campaign=planos_electricos", [PROPIO, *SIN_TEXTO])

    assert all("Planos" in href and "gu%C3%ADa" not in href for href in hrefs)


@pytest.mark.parametrize(
    ("campania", "mensaje"),
    [
        ("anatomia-reemplazo-01", "sobre reemplazo de equipos y quiero consultar por mi planta"),
        ("tecnica-03", "Vi su publicación técnica y tengo una consulta"),
        ("oficio-02", "Vi su publicación en LinkedIn y quiero hacerle una consulta"),
        ("Trayectoria_01", "Vi su publicación en LinkedIn y quiero hacerle una consulta"),
        ("anatomia-reemplazo-112", "sobre reemplazo de equipos"),
        ("manifiesto", "Vi el manifiesto de DataMaq"),
    ],
)
def test_series_de_publicaciones_se_resuelven_por_prefijo(campania: str, mensaje: str) -> None:
    query = f"?utm_source=linkedin&utm_medium=social&utm_campaign={campania}"
    (href,) = _hrefs_tras_actualizar(query, [PROPIO])

    assert mensaje in unquote(href)
