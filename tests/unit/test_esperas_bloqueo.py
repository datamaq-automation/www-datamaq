"""tests/unit/test_esperas_bloqueo.py — MySQL corta una de dos transacciones que se bloquean entre sí: hay que repetirla."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from datetime import UTC, datetime
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy.exc import OperationalError

from src.infrastructure.persistence.repositories.esperas_repository import INTENTOS, EsperasRepositorySQL

pytestmark = pytest.mark.asyncio

VENCE = datetime(2026, 12, 28, 10, 0, tzinfo=UTC)


def _error(codigo: int) -> OperationalError:
    return OperationalError("UPDATE", {}, Exception(codigo, "texto del motor"))


def _repositorio(*resultados: object) -> tuple[EsperasRepositorySQL, AsyncMock]:
    ejecutar = AsyncMock(side_effect=resultados)
    motor = MagicMock()
    motor.begin.return_value.__aenter__ = AsyncMock(return_value=MagicMock(execute=ejecutar))
    motor.begin.return_value.__aexit__ = AsyncMock(return_value=False)
    return EsperasRepositorySQL(motor), ejecutar


async def test_un_bloqueo_se_repite_en_otra_transaccion() -> None:
    esperas, ejecutar = _repositorio(_error(1213), MagicMock(rowcount=1))
    await esperas.anotar(12, VENCE)
    assert ejecutar.await_count == 2


@pytest.mark.parametrize(("codigo", "veces"), [(1213, INTENTOS), (2013, 1)], ids=["bloqueo_que_sigue", "otro_error"])
async def test_no_insiste_sin_fin_ni_con_otros_errores(codigo: int, veces: int) -> None:
    esperas, ejecutar = _repositorio(*[_error(codigo)] * 10)
    with pytest.raises(OperationalError):
        await esperas.anotar(12, VENCE)
    assert ejecutar.await_count == veces
