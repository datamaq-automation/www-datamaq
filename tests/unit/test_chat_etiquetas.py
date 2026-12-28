"""tests/unit/test_chat_etiquetas.py — Al pasar a una persona, el robot suma sus etiquetas y no quita ninguna."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import json
import logging
from unittest.mock import AsyncMock

import httpx
import pytest

from src.adapters.chat.gateways.chatwoot_gateway import ChatwootGateway

PROPIAS = ["linea-otra", "fuera-de-alcance"]


async def _derivar(lectura: httpx.Response) -> list[tuple[str, dict[str, object]]]:
    """Lo que se guardó en Chatwoot, en orden."""
    guardado: list[tuple[str, dict[str, object]]] = []

    def servidor(pedido: httpx.Request) -> httpx.Response:
        if pedido.method == "GET":
            return lectura
        guardado.append((pedido.url.path.rsplit("/", 1)[-1], json.loads(pedido.content)))
        return httpx.Response(200, json={})

    chat = ChatwootGateway(
        "https://chat.test",
        "1",
        "token-de-prueba",
        logging.getLogger("prueba"),
        esperar=AsyncMock(),
        transporte=httpx.MockTransport(servidor),
    )
    await chat.derivar(7, PROPIAS)
    return guardado


ABIERTA = ("toggle_status", {"status": "open"})


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("puestas", "quedan"),
    [
        ([], PROPIAS),
        (["cliente"], ["cliente", *PROPIAS]),
        (["linea-otra", "cliente"], ["linea-otra", "cliente", "fuera-de-alcance"]),
    ],
)
async def test_suma_las_suyas_y_conserva_las_puestas_a_mano(puestas: list[str], quedan: list[str]) -> None:
    guardado = await _derivar(httpx.Response(200, json={"payload": puestas}))
    assert guardado == [("labels", {"labels": quedan}), ABIERTA]


@pytest.mark.asyncio
async def test_si_ya_estan_todas_no_guarda_nada() -> None:
    assert await _derivar(httpx.Response(200, json={"payload": [*PROPIAS, "cliente"]})) == [ABIERTA]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "lectura",
    [
        httpx.Response(500),
        httpx.Response(401, json={}),
        httpx.Response(200, json={}),
        httpx.Response(200, json={"payload": None}),
        httpx.Response(200, text="<html>"),
    ],
)
async def test_si_no_puede_leerlas_pasa_igual_sin_pisar_ninguna(lectura: httpx.Response) -> None:
    assert await _derivar(lectura) == [ABIERTA]
