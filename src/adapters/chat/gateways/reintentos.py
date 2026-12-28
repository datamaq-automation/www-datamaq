"""src/adapters/chat/gateways/reintentos.py — Reintentos con tope para los pedidos a Chatwoot."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio
from collections.abc import Awaitable, Callable

import httpx

Esperar = Callable[[float], Awaitable[None]]

PAUSAS_S = (1.0, 4.0)
_TRANSITORIOS = frozenset({408, 429, 500, 502, 503, 504})
_NO_PROCESADO = frozenset({429, 503})
_SIN_CONEXION = (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout)


async def pedir_con_reintentos(
    pedir: Callable[[], Awaitable[httpx.Response]], *, repetible: bool, esperar: Esperar = asyncio.sleep
) -> httpx.Response:
    """Repite ante una falla transitoria. Con `repetible=False` (enviar un mensaje) lo hace solo si es seguro que
    Chatwoot no lo procesó: ante un corte a mitad de camino, reintentar podría mandarlo dos veces."""
    codigos = _TRANSITORIOS if repetible else _NO_PROCESADO
    for pausa in PAUSAS_S:
        try:
            respuesta = await pedir()
        except httpx.TransportError as exc:
            if not repetible and not isinstance(exc, _SIN_CONEXION):
                raise
        else:
            if respuesta.status_code not in codigos:
                return respuesta
        await esperar(pausa)
    return await pedir()
