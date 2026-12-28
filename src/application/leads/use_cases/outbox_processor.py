"""src/application/leads/use_cases/outbox_processor.py — Procesador de reintentos para Transactional Outbox (ISO 9001 §8.2.3)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import json
import logging

from src.domain.leads.entities import AvisoPendiente
from src.domain.leads.ports import LeadRepository, NotificationGateway
from src.domain.leads.services.avisos import (
    ESPERAS_MIN,
    con_avance,
    faltantes,
    motivo_de,
    texto_de_alarma,
    toca_alarma,
)

logger = logging.getLogger(__name__)

# Antigüedad mínima de una alerta sin intentos antes de que la tome el worker: supera de sobra la suma
# de los tiempos de espera de los canales, así no se pisa con el envío en curso del propio request.
MARGEN_ENVIO_EN_CURSO_S = 120


class OutboxNotificationProcessor:
    """Procesa notificaciones pendientes en la tabla lead_notifications_outbox."""

    def __init__(
        self,
        repository: LeadRepository,
        notification_gateway: NotificationGateway,
    ) -> None:
        self._repository = repository
        self._notification_gateway = notification_gateway

    async def process_pending(
        self,
        limit: int = 10,
        max_attempts: int = 5,
        min_age_s: int = 0,
    ) -> dict[str, int]:
        """Recupera registros pendientes y reintenta el despacho con auditoría."""
        pending_records = await self._repository.get_pending_outbox(
            limit=limit, max_attempts=max_attempts, min_age_s=min_age_s, esperas_min=ESPERAS_MIN
        )
        sent_count = 0
        for record in pending_records:
            if await self._reintentar(record, max_attempts):
                sent_count += 1
        return {
            "processed": len(pending_records),
            "sent": sent_count,
            "failed": len(pending_records) - sent_count,
        }

    async def _reintentar(self, record: AvisoPendiente, max_attempts: int) -> bool:
        """True si el aviso ya salió por todos los canales. Si no, queda anotado y puede sonar la alarma."""
        outbox_id = record["id"]
        lead_id = record["lead_id"]
        faltan: dict[str, str] = {}
        guardado: dict[str, object] | None = None
        entregado = False
        try:
            payload: dict[str, object] = json.loads(record["payload"])
            result = await self._notification_gateway.notify_lead(payload)
            guardado = con_avance(payload, result)
            faltan = faltantes(result)
            entregado = not faltan and result.get("status") in {"sent", "completed"}
            if entregado:
                await self._repository.mark_outbox_sent(outbox_id)
                logger.info(
                    "[OutboxProcessor] Notificación enviada con éxito: outbox_id=%s lead_id=%s", outbox_id, lead_id
                )
                return True
            motivo = motivo_de(faltan) if faltan else str(result.get("reason", "gateway_not_sent"))
        except Exception as exc:  # noqa: BLE001
            # Solo el tipo y sin traceback: el mensaje puede traer datos del pedido.
            motivo = type(exc).__name__
        logger.warning("[OutboxProcessor] Despacho incompleto: outbox_id=%s lead_id=%s %s", outbox_id, lead_id, motivo)
        # Fuera del except: si la base también falla, su traceback no arrastra la excepción del aviso.
        await self._repository.mark_outbox_failed(outbox_id, motivo, max_attempts=max_attempts, payload=guardado)
        intento = record["attempts"] + 1
        if not entregado and toca_alarma(intento, max_attempts):
            await self._dar_la_alarma(lead_id, faltan, ultimo=intento >= max_attempts)
        return False

    async def _dar_la_alarma(self, lead_id: str, faltan: dict[str, str], *, ultimo: bool) -> None:
        """Avisa por un canal que funcione. Sin ninguno, queda en el registro."""
        if faltan:
            asunto, cuerpo = texto_de_alarma(lead_id, faltan, ultimo=ultimo)
            if await self._notification_gateway.avisar_al_equipo(asunto, cuerpo, salvo=faltan):
                return
        logger.error("[OutboxProcessor] El aviso de lead_id=%s no salió y no hay otro canal para avisarlo", lead_id)
