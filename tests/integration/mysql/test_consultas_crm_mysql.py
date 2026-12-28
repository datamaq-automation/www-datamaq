"""tests/integration/mysql/test_consultas_crm_mysql.py — En MySQL, cada consulta la toma un solo proceso."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio
import json

import pytest

from src.domain.leads.entities import EstadoCrm, Lead, VinculoCrm
from src.domain.leads.value_objects import ContactInfo
from src.infrastructure.persistence.repositories.consultas_crm_repository import ConsultasCrmRepositorySQL
from src.infrastructure.persistence.repositories.lead_repository_mysql import LeadRepositorySQL, engine_compartido
from tests.integration.mysql.conftest import Consultar

pytestmark = pytest.mark.asyncio

FILAS = "SELECT status, payload, sent_at FROM lead_notifications_outbox WHERE channel = 'chatwoot'"


async def _guardar() -> ConsultasCrmRepositorySQL:
    lead = Lead.create(ContactInfo(name="Ana", email="ana@planta.com.ar"), "Hola")
    await LeadRepositorySQL().save_with_outbox(lead, {}, abrir_conversacion=True)
    return ConsultasCrmRepositorySQL(engine_compartido())


async def test_la_toma_uno_solo_y_guarda_la_conversacion(consultar: Consultar) -> None:
    consultas = await _guardar()
    tomadas = [c for c in await asyncio.gather(*(consultas.tomar() for _ in range(5))) if c]
    assert [c.nombre for c in tomadas] == ["Ana"]
    assert await consultas.tomar() is None
    assert await consultas.pasar_a(tomadas[0], EstadoCrm.CREANDO)
    assert await consultas.pasar_a(tomadas[0], EstadoCrm.CREADA, vinculo=VinculoCrm("3", 7, 31))
    [fila] = await consultar(FILAS)
    assert fila["status"] == "sent"
    assert fila["sent_at"] is not None
    assert json.loads(fila["payload"]) == {"cuenta": "3", "contacto": 7, "conversacion": 31}


async def test_un_intento_viejo_no_pisa_al_nuevo_y_lo_cortado_vence(consultar: Consultar) -> None:
    consultas = await _guardar()
    vieja = await consultas.tomar()
    assert vieja is not None
    hace_rato = "UPDATE lead_notifications_outbox SET last_attempt_at = NOW() - INTERVAL 6 MINUTE"
    await consultar(hace_rato)
    nueva = await consultas.tomar()
    assert nueva is not None
    assert not await consultas.pasar_a(vieja, EstadoCrm.CREANDO)
    assert await consultas.pasar_a(nueva, EstadoCrm.CREANDO)
    assert await consultas.cerrar_vencida() is None
    await consultar(hace_rato)
    assert await consultas.cerrar_vencida() == (nueva.lead_id, EstadoCrm.INCIERTA)
    [fila] = await consultar(FILAS)
    assert fila["status"] == "crm_uncertain"
