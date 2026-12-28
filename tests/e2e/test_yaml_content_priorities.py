"""tests/e2e/test_yaml_content_priorities.py — Contrato RED: prioridades de la propuesta de valor en la home.

Verifica que la home vende Instalación en campo (núcleo) y Consultoría en Gestión de la
Energía (2º pilar), con Xubio degradado a accesorio (solo 4ª tarjeta + select del formulario).
"""

from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from src.application.content.dtos.content_dto import ContentModel
from src.infrastructure.composicion.content import crear_data_service
from src.infrastructure.fastapi.app import app

ORDEN_TARJETAS = ["instalacion-powermeter", "retrofit-iot"]


def _contenido() -> ContentModel:
    return crear_data_service().get_contenido().content


# --- Q1: el hero no promete Xubio ---
def test_q1_hero_no_menciona_xubio() -> None:
    hero = _contenido().hero
    assert "Xubio" not in hero.title
    assert "Xubio" not in hero.subtitle


# --- Q2: el CTA secundario del hero lleva a casos reales ---
def test_q2_cta_secundario_apunta_a_casos() -> None:
    cta = _contenido().hero.secondaryCta
    assert cta.href == "#casos"
    assert cta.label == "Ver Casos Reales"


# --- Q3: solo lo que DataMaq hace: instalar equipos Powermeter (decisión del dueño, 2026-12-23) ---
def test_q3_tarjetas_en_orden_de_prioridad() -> None:
    ids = [card.id for card in _contenido().services.cards]
    assert ids == ORDEN_TARJETAS


# --- Q4: los demás trabajos se derivan, y se dice quién responde ---
def test_q4_los_otros_trabajos_se_derivan() -> None:
    otros = _contenido().services.otros
    assert otros is not None
    assert "cotiza, factura y responde" in otros.texto
    assert "solo si estás de acuerdo" in otros.texto
    propias = {card.cta_href for card in _contenido().services.cards}
    assert propias.isdisjoint({enlace.href for enlace in otros.enlaces})


# --- Q5: el formulario ofrece las opciones de calificación B2B y no contiene términos obsoletos ---
def test_q5_select_offers_calificacion_b2b() -> None:
    select = _contenido().contact.steps[1].fields[0]
    assert select.options is not None
    valores = [opcion.value for opcion in select.options]
    opciones_b2b_esperadas = [
        "obras-montaje-tgbt",
        "adquisicion-datos-produccion",
        "auditoria-calidad-red-csc",
        "smartplus-transformadores-ti",
        "otro",
    ]
    for opt in opciones_b2b_esperadas:
        assert opt in valores, f"Opción esperada '{opt}' no encontrada en el select"
    assert "consultoria-energia" not in valores
    assert "smartplus-energia" not in valores
    assert "integracion-erp" not in valores


# --- Q6: proceso, perfil y FAQ sin Xubio ---
def test_q6_proceso_perfil_faq_sin_xubio() -> None:
    contenido = _contenido()
    for step in contenido.process.steps:
        assert "Xubio" not in step.title
        assert "Xubio" not in step.text
    assert contenido.profile.description is not None
    assert "Xubio" not in contenido.profile.description
    for pregunta in contenido.faq.questions:
        assert "Xubio" not in pregunta.question
        assert "Xubio" not in pregunta.answer


def test_q6b_servicios_sin_tarjeta_ni_mencion_xubio() -> None:
    ids = [card.id for card in _contenido().services.cards]
    assert "integracion-erp" not in ids
    for card in _contenido().services.cards:
        assert "Xubio" not in card.title
        assert "Xubio" not in card.description


# --- Q7: el encabezado de servicios no vende Xubio ---
def test_q7_services_header_sin_xubio() -> None:
    servicios = _contenido().services
    assert "Xubio" not in servicios.title
    assert servicios.description is not None
    assert "Xubio" not in servicios.description


# --- Q8: el HTML renderiza tarjeta nueva, CTA nuevo e icono nuevo ---
@pytest.mark.asyncio
async def test_q8_home_renders_consultoria_y_cta_casos() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/")

    assert response.status_code == 200
    html = response.text
    assert "Consultoría en Gestión de la Energía" in html
    assert "Ver Casos Reales" in html
    assert "bar-chart-line-fill" in html
    assert "Xubio" not in html


# --- Q9: el HTML del select renderiza las opciones B2B industriales ---
@pytest.mark.asyncio
async def test_q9_select_renders_calificacion_b2b() -> None:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/")

    assert response.status_code == 200
    assert 'value="obras-montaje-tgbt"' in response.text
    assert 'value="adquisicion-datos-produccion"' in response.text
    assert 'value="auditoria-calidad-red-csc"' in response.text
    assert 'value="smartplus-transformadores-ti"' in response.text
    assert 'value="consultoria-energia"' not in response.text


# --- El dibujo de la portada es una ilustración: no se rotula como dato en vivo (AGENTS §7.5) ---
def test_la_portada_no_rotula_en_vivo_una_ilustracion() -> None:
    plantilla = Path("templates/sitio/partials/components/hero.html").read_text(encoding="utf-8")
    assert "En vivo" not in plantilla
