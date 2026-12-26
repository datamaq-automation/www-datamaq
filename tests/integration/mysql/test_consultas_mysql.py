"""tests/integration/mysql/test_consultas_mysql.py — Ninguna consulta se pierde al guardarla en MySQL (issue #340)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import json
import uuid
from typing import Any

import httpx
import pytest

from src.application.leads.dtos.lead_dto import ContactSubmitPayload
from src.domain.chat.entities import LINEAS
from src.domain.leads.entities import Lead
from src.domain.leads.value_objects import ContactInfo, DuplicateSubmissionError
from src.infrastructure.persistence.models.leads import Base
from src.infrastructure.persistence.repositories.lead_repository_mysql import LeadRepositorySQL
from tests.integration.mysql.conftest import Consultar

pytestmark = pytest.mark.asyncio

TODO = """
    SELECT l.*, o.payload, o.status AS estado_aviso, s.submission_key
    FROM leads l
    LEFT JOIN lead_notifications_outbox o ON o.lead_id = l.id
    LEFT JOIN lead_submissions s ON s.lead_id = l.id
    ORDER BY l.created_at
"""
EMOJI = "😀"
TEXTO_MAXIMO = 2000


async def _por_chat(cliente: httpx.AsyncClient, texto: str, **extra: Any) -> httpx.Response:
    cuerpo = {"texto": texto, "origen": {"pagina_origen": "/contact"}, **extra}
    respuesta = await cliente.post("/api/chat/mensajes", json=cuerpo)
    assert respuesta.status_code == 200, respuesta.text
    assert respuesta.json()["registrada"] is True
    return respuesta


async def _por_formulario(cliente: httpx.AsyncClient, **campos: Any) -> httpx.Response:
    cuerpo = {
        "name": "Ana Muñoz",
        "email": "ana@example.com",
        "comment": "No enfría la cámara",
        "submissionKey": str(uuid.uuid4()),
        **campos,
    }
    respuesta = await cliente.post("/api/v1/contact", json=cuerpo)
    assert respuesta.status_code == 201, respuesta.text
    return respuesta


async def test_corre_en_el_modo_pedido_y_con_el_esquema_de_las_migraciones(consultar: Consultar, modo: str) -> None:
    [fila] = await consultar("SELECT @@SESSION.sql_mode AS modo, (SELECT COUNT(*) FROM alembic_version) AS versiones")
    assert set(fila["modo"].split(",")) == set(modo.split(","))
    assert fila["versiones"] == 1


@pytest.mark.parametrize(
    ("contacto", "telefono", "email"),
    [("11 5555-1234", "11 5555-1234", None), ("ana@example.com", None, "ana@example.com")],
)
async def test_sin_crm_quedan_la_consulta_el_aviso_y_la_clave(
    cliente: httpx.AsyncClient, consultar: Consultar, contacto: str, telefono: str | None, email: str | None
) -> None:
    await _por_chat(cliente, contacto, pendientes=["No enfría la cámara 🥶"])
    [fila] = await consultar(TODO)
    assert (fila["phone"], fila["email"], fila["lead_source"]) == (telefono, email, "chat")
    assert fila["comment"].endswith(f"No enfría la cámara 🥶\n{contacto}")
    assert str(uuid.UUID(fila["submission_key"])) == fila["submission_key"], "la clave se guardó recortada"
    assert json.loads(fila["payload"])["comment"] == fila["comment"]


async def test_dos_consultas_seguidas_del_mismo_contacto_quedan_las_dos(
    cliente: httpx.AsyncClient, consultar: Consultar
) -> None:
    await _por_chat(cliente, "ana@example.com")
    await _por_chat(cliente, "Es en Garín", contacto="ana@example.com")
    filas = await consultar(TODO)
    assert [f["email"] for f in filas] == ["ana@example.com"] * 2
    assert len({f["submission_key"] for f in filas}) == 2
    assert all(f["payload"] for f in filas)


@pytest.mark.parametrize("relleno", ["a", "ñ", EMOJI, '"', "\\", "\n", "\x01"], ids=ascii)
async def test_un_comentario_larguisimo_se_guarda(
    cliente: httpx.AsyncClient, consultar: Consultar, relleno: str
) -> None:
    # Los extremos no son espacios: el DTO los recorta.
    largo = "x" + relleno * (TEXTO_MAXIMO - 2) + "x"
    await _por_chat(cliente, "ana@example.com", pendientes=[largo] * 5)
    [fila] = await consultar(TODO)
    assert fila["comment"].count(largo) == 5
    assert json.loads(fila["payload"])["email"] == "ana@example.com"


async def test_el_origen_mas_largo_que_acepta_el_panel_se_guarda(
    cliente: httpx.AsyncClient, consultar: Consultar
) -> None:
    origen = {
        "pagina_origen": "/" + "ñ" * 299,
        "utm_campaign": EMOJI * 200,
        "localidad": "ñ" * 120,
        "linea": EMOJI * 60,
    }
    await _por_chat(cliente, "ana@example.com", origen=origen)
    [fila] = await consultar(TODO)
    assert fila["page_location"] == origen["pagina_origen"]
    assert fila["utm_campaign"] == origen["utm_campaign"]
    assert fila["geographic_location"] == origen["localidad"]
    assert fila["servicio_interes"] == origen["linea"]


@pytest.mark.parametrize("linea", [o.valor for o in LINEAS])
async def test_cada_linea_de_servicio_entra(cliente: httpx.AsyncClient, consultar: Consultar, linea: str) -> None:
    await _por_chat(cliente, "ana@example.com", origen={"linea": linea})
    [fila] = await consultar(TODO)
    assert fila["servicio_interes"] == next(o.titulo for o in LINEAS if o.valor == linea)


@pytest.mark.parametrize(
    "contacto",
    ["11" + " " * 30 + "5555" + " " * 30 + "1234", "a" * 300 + "@example.com"],
    ids=["telefono_con_espacios", "email_largo"],
)
async def test_un_contacto_que_no_entra_no_pierde_la_consulta(
    cliente: httpx.AsyncClient, consultar: Consultar, contacto: str
) -> None:
    await _por_chat(cliente, contacto)
    [fila] = await consultar(TODO)
    assert contacto in fila["comment"]
    # Un teléfono o un correo recortado es peor que ninguno: parece bueno y no sirve.
    if "@" in contacto:
        assert fila["email"] is None
    else:
        assert fila["phone"] == "1155551234"


async def test_formulario_normal(cliente: httpx.AsyncClient, consultar: Consultar) -> None:
    await _por_formulario(cliente, comment="No enfría la cámara 🥶", phone="+54 9 11 5555-1234")
    [fila] = await consultar(TODO)
    assert (fila["name"], fila["phone"]) == ("Ana Muñoz", "+54 9 11 5555-1234")
    assert "🥶" in fila["comment"]
    assert fila["submission_key"]
    assert json.loads(fila["payload"])["name"] == "Ana Muñoz"


async def test_un_reintento_del_formulario_no_duplica(cliente: httpx.AsyncClient, consultar: Consultar) -> None:
    clave = str(uuid.uuid4())
    await _por_formulario(cliente, submissionKey=clave)
    repetido = await cliente.post(
        "/api/v1/contact",
        json={"name": "Ana", "email": "ana@example.com", "comment": "Otra vez", "submissionKey": clave},
    )
    assert repetido.json()["submitStatus"] == "duplicate"
    assert len(await consultar(TODO)) == 1


async def test_el_formulario_con_cada_campo_al_maximo_se_guarda(
    cliente: httpx.AsyncClient, consultar: Consultar
) -> None:
    """Los topes salen del DTO: si alguno supera a su columna, la consulta igual tiene que quedar."""
    fuera = {"email", "submissionKey", "website_url_hp", "empresa_verificacion", "qualificationStatus"}
    campos: dict[str, str] = {}
    for nombre, campo in ContactSubmitPayload.model_fields.items():
        maximo = next((m.max_length for m in campo.metadata if hasattr(m, "max_length")), None)
        if nombre not in fuera and maximo:
            campos[nombre] = EMOJI * maximo
    await _por_formulario(cliente, **campos, preferredContactChannel="whatsapp" * 10)
    [fila] = await consultar(TODO)
    assert fila["name"] == EMOJI * 120
    assert EMOJI * 3000 in fila["comment"]
    assert json.loads(fila["payload"])["email"] == "ana@example.com"


async def test_un_descarte_del_chatbot_se_guarda_sin_aviso(cliente: httpx.AsyncClient, consultar: Consultar) -> None:
    respuesta = await cliente.post(
        "/api/v1/contact",
        json={"name": "Ana", "comment": "Hogar", "qualificationStatus": "descartado", "rejectionReason": "ñ" * 200},
    )
    assert respuesta.status_code == 201, respuesta.text
    [fila] = await consultar(TODO)
    assert (fila["status"], fila["payload"]) == ("descartado", None)


async def test_dos_claves_largas_no_chocan_y_un_reintento_se_reconoce(consultar: Consultar) -> None:
    repositorio = LeadRepositorySQL()
    comun = "x" * 60
    consulta = Lead.create(contact=ContactInfo(name="Ana", email="ana@example.com"), comment="Hola")
    otra = Lead.create(contact=ContactInfo(name="Eva", email="eva@example.com"), comment="Hola")
    await repositorio.save_with_outbox(consulta, {}, submission_key=f"{comun}1")
    await repositorio.save_with_outbox(otra, {}, submission_key=f"{comun}2")
    with pytest.raises(DuplicateSubmissionError):
        await repositorio.save_with_outbox(otra, {}, submission_key=f"{comun}1")
    completada = Lead.create(contact=ContactInfo(name="Ana Muñoz", email="ana@example.com"), comment="Es en Garín")
    assert await repositorio.completar_por_clave(f"{comun}1", completada) == 1
    assert sorted(f["name"] for f in await consultar(TODO)) == ["Ana Muñoz", "Eva"]


async def test_el_modelo_y_las_migraciones_tienen_los_mismos_largos(consultar: Consultar) -> None:
    """El recorte usa los largos del modelo."""
    filas = await consultar(
        "SELECT table_name AS tabla, column_name AS columna, character_maximum_length AS largo "
        "FROM information_schema.columns WHERE table_schema = DATABASE() AND data_type = 'varchar'"
    )
    en_la_base = {(f["tabla"], f["columna"]): f["largo"] for f in filas}
    for nombre in ("leads", "lead_submissions", "lead_notifications_outbox"):
        for columna in Base.metadata.tables[nombre].columns:
            largo = getattr(columna.type, "length", None)
            if largo is not None:
                assert en_la_base[(nombre, columna.name)] == largo, f"{nombre}.{columna.name}"


@pytest.mark.parametrize(
    ("escrito", "guardado"),
    [
        ("llamame al 11 5555-1234 9 a 17 hs", None),
        ("El CUIT de la empresa es 20-12345678-3", None),
        ("+54  (9)  (011)  5555 - 12 34   ", "+54901155551234"),
        ("0054  (9)  (11)  5555 - 1234      ", "005491155551234"),
        ("4255 - 1234   /   35              ", None),
    ],
)
async def test_un_contacto_largo_no_se_convierte_en_un_numero_falso(
    consultar: Consultar, escrito: str, guardado: str | None
) -> None:
    """El robot guarda la respuesta tal cual, y esa respuesta no está en el comentario."""
    consulta = Lead.create(contact=ContactInfo(name="Ana", phone=escrito), comment="No enfría")
    await LeadRepositorySQL().save_with_outbox(consulta, {})
    [fila] = await consultar(TODO)
    assert fila["phone"] == guardado
    assert fila["comment"] == f"Contacto que escribió: {escrito}\nNo enfría"
