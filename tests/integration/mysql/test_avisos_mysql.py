"""tests/integration/mysql/test_avisos_mysql.py — Los reintentos de avisos en MySQL, que asigna las columnas en orden."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import json

import pytest

from src.domain.leads.entities import Lead
from src.domain.leads.services.avisos import ESPERAS_MIN
from src.domain.leads.value_objects import ContactInfo
from src.infrastructure.persistence.repositories.lead_repository_mysql import LeadRepositorySQL
from tests.integration.mysql.conftest import Consultar


async def _encolar(repo: LeadRepositorySQL) -> int:
    lead = Lead.create(contact=ContactInfo(name="Prueba", phone="+54 11 1111-1111"), comment="Consulta")
    aviso_id = await repo.save_with_outbox(lead, {"comment": "Consulta"})
    assert aviso_id is not None
    return aviso_id


@pytest.mark.asyncio
async def test_se_abandona_justo_en_el_ultimo_intento(consultar: Consultar) -> None:
    repo = LeadRepositorySQL()
    aviso_id = await _encolar(repo)
    estados: list[tuple[str, int]] = []
    for _ in range(3):
        await repo.mark_outbox_failed(aviso_id, "falta: telegram", max_attempts=3, payload={"comment": "ñandú 🙂"})
        (fila,) = await consultar("SELECT status, attempts, payload FROM lead_notifications_outbox")
        estados.append((fila["status"], fila["attempts"]))
        assert json.loads(fila["payload"]) == {"comment": "ñandú 🙂"}
    assert estados == [("pending", 1), ("pending", 2), ("failed", 3)]


@pytest.mark.asyncio
@pytest.mark.parametrize("intentos", [1, len(ESPERAS_MIN), len(ESPERAS_MIN) + 2])
async def test_espera_antes_de_reintentar(consultar: Consultar, intentos: int) -> None:
    repo = LeadRepositorySQL()
    await _encolar(repo)
    espera = ESPERAS_MIN[min(intentos, len(ESPERAS_MIN)) - 1]
    encontrados: list[int] = []
    for segundos in (espera * 60 - 30, espera * 60 + 1):
        await consultar(
            # Dos enteros de la propia prueba.
            f"UPDATE lead_notifications_outbox SET attempts = {intentos}, "  # noqa: S608
            f"last_attempt_at = DATE_SUB(CURRENT_TIMESTAMP, INTERVAL {segundos} SECOND)"
        )
        encontrados.append(len(await repo.get_pending_outbox(max_attempts=29, esperas_min=ESPERAS_MIN)))
    assert encontrados == [0, 1]
