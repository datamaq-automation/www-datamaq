"""tests/integration/mysql/test_esperas_mysql.py — Las esperas del chat en MySQL: una por conversación y un solo dueño (#353)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from src.domain.chat.entities import Espera
from src.infrastructure.persistence.repositories.esperas_repository import EsperasRepositorySQL
from src.infrastructure.persistence.repositories.lead_repository_mysql import engine_compartido
from tests.integration.mysql.conftest import Consultar

pytestmark = pytest.mark.asyncio

# Con más de medio segundo: MySQL redondearía al siguiente y la espera ya no se encontraría.
AHORA = datetime(2026, 12, 27, 10, 0, 0, 700_000, tzinfo=UTC)
PLAZO = timedelta(minutes=5)


async def _repositorio(consultar: Consultar) -> EsperasRepositorySQL:
    await consultar("DELETE FROM chat_esperas")
    return EsperasRepositorySQL(engine_compartido())


async def test_anotar_dos_veces_lo_mismo_deja_una(consultar: Consultar) -> None:
    esperas = await _repositorio(consultar)
    await asyncio.gather(*(esperas.anotar(12, AHORA) for _ in range(4)))
    await esperas.anotar(12, AHORA)
    [fila] = await consultar("SELECT * FROM chat_esperas")
    assert fila == {"conversacion_id": 12, "vence_en": datetime(2026, 12, 27, 10, 0), "tomada_hasta": None}  # noqa: DTZ001


async def test_la_toma_uno_solo_hasta_que_vence_el_plazo(consultar: Consultar) -> None:
    esperas = await _repositorio(consultar)
    await esperas.anotar(12, AHORA)
    tomadas = await asyncio.gather(*(esperas.tomar_vencida(AHORA, PLAZO) for _ in range(5)))
    assert [t.conversacion_id for t in tomadas if t] == [12]
    assert await esperas.tomar_vencida(AHORA + timedelta(minutes=4), PLAZO) is None
    assert await esperas.tomar_vencida(AHORA + PLAZO, PLAZO) is not None


async def test_borrar_o_postergar_no_pisa_una_espera_renovada(consultar: Consultar) -> None:
    esperas = await _repositorio(consultar)
    await esperas.anotar(12, AHORA)
    vieja = await esperas.tomar_vencida(AHORA, PLAZO)
    assert vieja is not None
    await esperas.anotar(12, AHORA + timedelta(minutes=10))
    await esperas.borrar(vieja)
    await esperas.postergar(vieja, AHORA + timedelta(hours=3))
    [fila] = await consultar("SELECT * FROM chat_esperas")
    assert (fila["vence_en"], fila["tomada_hasta"]) == (datetime(2026, 12, 27, 10, 10), None)  # noqa: DTZ001


async def test_postergar_la_suelta_y_borrar_la_quita(consultar: Consultar) -> None:
    esperas = await _repositorio(consultar)
    await esperas.anotar(12, AHORA)
    tomada = await esperas.tomar_vencida(AHORA, PLAZO)
    assert tomada is not None
    despues = AHORA + timedelta(minutes=2)
    await esperas.postergar(tomada, despues)
    assert await esperas.tomar_vencida(AHORA + timedelta(minutes=1), PLAZO) is None
    otra = await esperas.tomar_vencida(despues, PLAZO)
    assert otra is not None
    assert otra == Espera(12, despues.replace(microsecond=0))
    await esperas.borrar(otra)
    assert await consultar("SELECT * FROM chat_esperas") == []


async def test_descarta_solo_las_viejas(consultar: Consultar) -> None:
    esperas = await _repositorio(consultar)
    await esperas.anotar(12, AHORA - timedelta(hours=25))
    await esperas.anotar(13, AHORA)
    assert await esperas.descartar_anteriores(AHORA - timedelta(hours=24)) == 1
    assert [f["conversacion_id"] for f in await consultar("SELECT * FROM chat_esperas")] == [13]
