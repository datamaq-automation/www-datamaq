"""tests/unit/test_privacidad_texto.py — La política de privacidad describe lo que el sitio hace (Issue #242).

Decisión: decisions/2026-12-04_privacidad-www-describe-lo-que-se-hace.md (repo padre).
"""

from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def _texto_privacidad() -> str:
    datos = yaml.safe_load((REPO_ROOT / "data/content/legal.yaml").read_text(encoding="utf-8"))
    secciones = datos["privacy"]["sections"]
    return "\n".join(parrafo for seccion in secciones for parrafo in seccion["paragraphs"])


def test_nombra_los_proveedores_que_integra_el_codigo() -> None:
    texto = _texto_privacidad()
    for proveedor in ("DonWeb", "Cloudflare", "Turnstile", "Telegram", "Google", "Clarity", "jsDelivr"):
        assert proveedor in texto, proveedor


def test_declara_cloudflare_web_analytics_sin_consentimiento() -> None:
    """Cloudflare inyecta su beacon de Web Analytics antes del consentimiento (issue #261).

    Decisión: decisions/2026-12-04_declarar-cloudflare-web-analytics.md (repo padre).
    """
    cloudflare = next(p for p in _texto_privacidad().split("\n") if p.startswith("Cloudflare:"))
    assert "Web Analytics" in cloudflare
    assert "aunque rechaces las cookies" in cloudflare


def test_no_niega_terceros_ni_promete_plazos_que_no_se_ejecutan() -> None:
    texto = _texto_privacidad()
    for frase in ("No compartimos tus datos", "12 meses", "no tenemos un borrado automático"):
        assert frase not in texto, frase


def test_terminos_y_aviso_de_cookies_remiten_a_privacidad() -> None:
    legal = yaml.safe_load((REPO_ROOT / "data/content/legal.yaml").read_text(encoding="utf-8"))
    secciones = {s["title"][0]: " ".join(s["paragraphs"]) for s in legal["terms"]["sections"]}
    assert "datamaq.com.ar/privacidad" in secciones["3"]
    assert "datamaq.com.ar/privacidad" in secciones["4"]
    assert "Gestionar consentimiento" in secciones["4"]

    home = yaml.safe_load((REPO_ROOT / "data/content/home_sections.yaml").read_text(encoding="utf-8"))
    assert home["cookie_banner"]["more_info_link"] == "/privacidad"
    assert "política de privacidad" in home["cookie_banner"]["text"]


def test_el_formulario_no_promete_un_borrador_que_no_se_guarda() -> None:
    home = yaml.safe_load((REPO_ROOT / "data/content/home_sections.yaml").read_text(encoding="utf-8"))
    assert "borrador temporal" not in (REPO_ROOT / "data/content/home_sections.yaml").read_text(encoding="utf-8")
    notas = [v["privacy_note"] for v in home.values() if isinstance(v, dict) and "privacy_note" in v]
    assert notas == ["Usamos tus datos como se describe en la Política de privacidad (datamaq.com.ar/privacidad)."]


def test_describe_el_chat_de_atencion() -> None:
    """El chat guarda la conversación en un sistema propio, pide datos y remite a conservación y derechos."""
    datos = yaml.safe_load((REPO_ROOT / "data/content/legal.yaml").read_text(encoding="utf-8"))
    chat = next(s for s in datos["privacy"]["sections"] if "Chat" in s["title"])
    texto = " ".join(chat["paragraphs"])
    for fragmento in (
        "sistema propio de DataMaq",
        "alojado en nuestro servidor",
        "nombre, empresa, teléfono o correo y tu mensaje",
        "responder tu consulta",
        "sección 5",
        "acceso, rectificación o supresión",
        "info@datamaq.com.ar",
    ):
        assert fragmento in texto, fragmento


def test_dice_quienes_acceden_al_sistema_de_consultas() -> None:
    """Dos electricistas de confianza acceden al CRM (decisión 2026-12-20 del repo padre, actualizada el 2026-12-23)."""
    texto = _texto_privacidad()
    for fragmento in (
        "acceden DataMaq y los electricistas de confianza",
        "Pueden ver tus mensajes y tus datos de contacto, aunque tu consulta no se les haya derivado",
        "solo para responderte, cotizar o hacer el trabajo",
    ):
        assert fragmento in texto, fragmento
    for frase in ("es solo de DataMaq", "los colaboradores externos no lo tienen"):
        assert frase not in texto, frase


def test_cookies_declara_lo_que_guarda_el_chat() -> None:
    """Sección 7: nombre, duración y finalidad de lo que el chat crea, y que es recién con el primer mensaje (#261)."""
    datos = yaml.safe_load((REPO_ROOT / "data/content/legal.yaml").read_text(encoding="utf-8"))
    cookies = next(s for s in datos["privacy"]["sections"] if s["title"].startswith("7."))
    texto = " ".join(cookies["paragraphs"])
    for fragmento in (
        "cw_conversation",
        "365 días",
        "retomar tu conversación",
        "abrir el chat no crea ninguna cookie",
        "primer mensaje",
        "marca con el número de la conversación",
        "aunque hayas rechazado",
    ):
        assert fragmento in texto, fragmento
    # Eran del widget de Chatwoot, que el panel propio reemplazó.
    for fragmento in ("chatwoot_", "24 horas", "widget"):
        assert fragmento not in texto, fragmento


def test_los_plazos_de_conservacion_son_los_que_ejecuta_el_codigo() -> None:
    """La sección 5 promete lo que src/infrastructure/cli/anonimizar_leads.py hace: 24 meses y 10 años (decisión 2026-12-20)."""
    from src.domain.leads.services.retencion import CONVERTIDAS_MESES, NO_CONVERTIDAS_MESES

    datos = yaml.safe_load((REPO_ROOT / "data/content/legal.yaml").read_text(encoding="utf-8"))
    secciones = {s["title"][0]: " ".join(s["paragraphs"]) for s in datos["privacy"]["sections"]}
    conservacion, chat = secciones["5"], secciones["8"]
    assert f"{NO_CONVERTIDAS_MESES} meses" in conservacion
    assert f"{CONVERTIDAS_MESES // 12} años" in conservacion
    assert "artículo 328" in conservacion
    assert "anonimizamos" in conservacion
    assert "sección 5" in chat
    assert f"{NO_CONVERTIDAS_MESES} meses" in chat


def test_el_chat_de_la_aplicacion_tiene_su_propia_seccion() -> None:
    """La sección 8 (electricistas, clientes que no se borran) no vale para el chat de la app (#325).

    Decisión: decisions/2026-12-27_privacidad-chat-de-la-app.md (repo padre).
    """
    datos = yaml.safe_load((REPO_ROOT / "data/content/legal.yaml").read_text(encoding="utf-8"))
    secciones = {s["title"]: " ".join(s["paragraphs"]) for s in datos["privacy"]["sections"]}
    assert "8. Chat del sitio" in secciones
    app = secciones["9. Chat de la aplicación"]
    for fragmento in (
        "La sección 8 no se aplica acá",
        "con tu usuario de la aplicación, que puede ser tu correo",
        "No lo ven los demás usuarios de tu planta ni los electricistas",
        "24 meses desde el último mensaje",
        "info@datamaq.com.ar",
    ):
        assert fragmento in app, fragmento
    assert "del chat de la aplicación app.datamaq.com.ar" in datos["privacy"]["introduction"]


def test_describe_los_correos_que_llegan_a_la_casilla_publica() -> None:
    """Quedan en el mismo sistema que el chat, y su borrado no es automático: no se promete."""
    datos = yaml.safe_load((REPO_ROOT / "data/content/legal.yaml").read_text(encoding="utf-8"))
    secciones = {s["title"][0]: s["paragraphs"] for s in datos["privacy"]["sections"]}
    recibimos = next(p for p in secciones["2"] if p.startswith("Si nos escribís por correo"))
    assert "los archivos que adjuntes" in recibimos
    destino = next(p for p in secciones["4"] if p.startswith("Correos que nos mandás"))
    for fragmento in (
        "nuestro servidor de correo",
        "mismo sistema propio que usamos para el chat",
        "pero no los mensajes",
    ):
        assert fragmento in destino, fragmento
    plazo = next(p for p in secciones["5"] if p.startswith("Los correos que nos mandás"))
    for fragmento in ("24 meses", "10 años", "los borramos a mano"):
        assert fragmento in plazo, fragmento


def test_describe_la_conversacion_que_abre_el_formulario() -> None:
    """Textos aprobados por el dueño (2026-12-28): quién la lee, qué ve quien atiende el chat y cómo se borra."""
    datos = yaml.safe_load((REPO_ROOT / "data/content/legal.yaml").read_text(encoding="utf-8"))
    secciones = {s["title"][0]: s["paragraphs"] for s in datos["privacy"]["sections"]}
    destino = next(p for p in secciones["4"] if p.startswith("Formularios del sitio:"))
    assert "La lee el responsable del sitio" in destino
    assert "pero no lo que escribiste en el formulario, ni el teléfono que dejaste ahí" in destino
    assert "borramos a mano, el mismo día, la conversación que abrió" in " ".join(secciones["5"])
    acceso = next(p for p in secciones["8"] if "electricistas de confianza" in p)
    assert acceso.startswith("A las conversaciones del chat del sitio acceden")


def test_el_borrado_se_describe_como_se_hace() -> None:
    """El proceso mensual solo avisa y borra una persona; y los correos ya no van a una cuenta aparte."""
    texto = _texto_privacidad()
    assert "Cada mes, un proceso en nuestro servidor nos avisa" in texto
    assert texto.count("Los avisos que ya salieron por correo y Telegram") == 1
    for frase in ("proceso programado", "cuenta aparte"):
        assert frase not in texto.lower(), frase
