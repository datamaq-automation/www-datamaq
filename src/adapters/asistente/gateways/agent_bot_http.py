"""src/adapters/asistente/gateways/agent_bot_http.py — Módulo asistente DataMaq."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import logging
from typing import cast

import httpx

from src.domain.asistente.ports import ResponderAgentBotGateway

log = logging.getLogger("asistente.agent_bot")


class AgentBotHttpGateway(ResponderAgentBotGateway):
    """Cliente HTTP síncrono para responder y etiquetar conversaciones desde Chatwoot Agent Bot."""

    def __init__(
        self,
        *,
        base_url: str,
        account_id: str,
        bot_token: str,
        timeout: float = 8.0,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._account_id = account_id
        self._headers = {"api_access_token": bot_token, "Content-Type": "application/json"}
        self._timeout = timeout

    def responder(self, conversacion_remota_id: str, contenido: str) -> str | None:
        try:
            with httpx.Client(timeout=self._timeout) as client:
                res = client.post(
                    f"{self._base}/api/v1/accounts/{self._account_id}/conversations/{conversacion_remota_id}/messages",
                    headers=self._headers,
                    json={"content": contenido, "message_type": "outgoing"},
                )
                res.raise_for_status()
                data: dict[str, object] = res.json()
                return str(data.get("id", "")) or None
        except Exception as exc:  # pragma: no cover - red externa
            log.warning("Error respondiendo Agent Bot (%s): %s", conversacion_remota_id, exc)
            return None

    def etiquetar(self, conversacion_remota_id: str, etiqueta: str) -> None:
        existentes = self.leer_etiquetas(conversacion_remota_id) or frozenset()
        nuevas = sorted(existentes | {etiqueta})
        try:
            with httpx.Client(timeout=self._timeout) as client:
                res = client.post(
                    f"{self._base}/api/v1/accounts/{self._account_id}/conversations/{conversacion_remota_id}/labels",
                    headers=self._headers,
                    json={"labels": nuevas},
                )
                res.raise_for_status()
        except Exception as exc:  # pragma: no cover - red externa
            log.warning("Error etiquetando Agent Bot (%s): %s", conversacion_remota_id, exc)

    def leer_etiquetas(self, conversacion_remota_id: str) -> frozenset[str] | None:
        try:
            with httpx.Client(timeout=self._timeout) as client:
                res = client.get(
                    f"{self._base}/api/v1/accounts/{self._account_id}/conversations/{conversacion_remota_id}/labels",
                    headers=self._headers,
                )
                if not res.is_success:
                    return None
                data: dict[str, object] = res.json()
                payload = data.get("payload", [])
                if isinstance(payload, list):
                    return frozenset(str(x) for x in cast(list[object], payload))
        except Exception as exc:  # pragma: no cover - red externa
            log.warning("Error leyendo etiquetas Agent Bot (%s): %s", conversacion_remota_id, exc)
        return None
