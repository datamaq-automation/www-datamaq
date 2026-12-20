"""src/infrastructure/fastapi/routers/chatwoot_routes.py — Webhook del Agent Bot de Chatwoot (issue #261)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import time

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request

from src.adapters.chat.controllers.webhook_controller import ChatwootWebhookController
from src.infrastructure.composicion.chat import obtener_controlador_chat

router = APIRouter(prefix="/integraciones/chatwoot", tags=["integraciones"])


@router.post("/webhook", status_code=202)
async def webhook_chatwoot(
    request: Request,
    tareas: BackgroundTasks,
    controlador: ChatwootWebhookController | None = Depends(obtener_controlador_chat),
) -> dict[str, str]:
    """Responde 202 al instante y atiende el mensaje en segundo plano (Chatwoot corta a los 5 s)."""
    if controlador is None:
        raise HTTPException(status_code=404, detail="No encontrado")
    cuerpo = await request.body()
    firma_ok = controlador.firma_valida(
        cuerpo,
        request.headers.get("x-chatwoot-timestamp"),
        request.headers.get("x-chatwoot-signature"),
        time.time(),
    )
    if not firma_ok:
        raise HTTPException(status_code=401, detail="Firma inválida")
    tareas.add_task(controlador.procesar, cuerpo)
    return {"status": "accepted"}
