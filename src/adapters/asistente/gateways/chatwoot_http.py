"""src/adapters/asistente/gateways/chatwoot_http.py — Módulo asistente DataMaq."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import hmac
import logging
from collections.abc import Mapping
from typing import Any

import httpx

from src.domain.asistente.ports import CanalChatwootGateway, EstadoChatwootRepository
from src.domain.asistente.value_objects import MensajeOperador

log = logging.getLogger("asistente.chatwoot")


def verificar_token_webhook(secreto: str, recibido: str) -> bool:
    """Compara tokens de webhook en tiempo constante."""
    if not secreto or not recibido:
        return False
    return hmac.compare_digest(secreto.encode("utf-8"), recibido.encode("utf-8"))


class ChatwootHttpGateway(CanalChatwootGateway):
    """Implementación síncrona sobre HTTP de CanalChatwootGateway con httpx."""

    def __init__(
        self,
        *,
        base_url: str,
        api_token: str,
        account_id: str,
        inbox_id: str,
        estado: EstadoChatwootRepository,
        timeout: float = 8.0,
    ) -> None:
        self._base = base_url.rstrip("/")
        self._account_id = account_id
        self._inbox_id = inbox_id
        self._estado = estado
        self._timeout = timeout
        self._headers = {"api_access_token": api_token, "Content-Type": "application/json"}

    @property
    def estado(self) -> EstadoChatwootRepository:
        return self._estado

    def iniciar_conversacion(self, sesion_id: str) -> str | None:
        existente = self._estado.remota_de(sesion_id)
        if existente is not None:
            return existente
        try:
            with httpx.Client(timeout=self._timeout) as client:
                c_res = client.post(
                    f"{self._base}/api/v1/accounts/{self._account_id}/contacts",
                    headers=self._headers,
                    json={
                        "inbox_id": int(self._inbox_id),
                        "name": f"Visitante {sesion_id[:8]}",
                        "identifier": sesion_id,
                    },
                )
                c_res.raise_for_status()
                c_data: dict[str, Any] = c_res.json()  # any-justified: JSON de Chatwoot, el except cubre otra forma
                payload_c = c_data.get("payload", c_data)
                contact_id = payload_c.get("contact", payload_c).get("id")
                source_id = str(payload_c.get("contact_inbox", {}).get("source_id") or sesion_id)

                conv_res = client.post(
                    f"{self._base}/api/v1/accounts/{self._account_id}/conversations",
                    headers=self._headers,
                    json={"inbox_id": int(self._inbox_id), "contact_id": contact_id, "source_id": source_id},
                )
                conv_res.raise_for_status()
                conv_data: dict[str, object] = conv_res.json()
                remota_id = str(conv_data.get("id", ""))
                if remota_id:
                    self._estado.vincular(sesion_id, remota_id, source_id)
                    return remota_id
        except Exception as exc:  # pragma: no cover - red externa
            log.warning("No se pudo iniciar conversación Chatwoot: %s", exc)
        return None

    def enviar_mensaje(self, sesion_id: str, contenido: str, *, tipo: str = "incoming") -> None:
        remota_id = self._estado.remota_de(sesion_id) or self.iniciar_conversacion(sesion_id)
        if not remota_id:
            return
        try:
            with httpx.Client(timeout=self._timeout) as client:
                res = client.post(
                    f"{self._base}/api/v1/accounts/{self._account_id}/conversations/{remota_id}/messages",
                    headers=self._headers,
                    json={"content": contenido, "message_type": tipo},
                )
                res.raise_for_status()
        except Exception as exc:  # pragma: no cover - red externa
            log.warning("Error enviando mensaje a Chatwoot (%s): %s", remota_id, exc)

    def enviar_audio(self, sesion_id: str, audio_wav: bytes, nombre: str = "consulta.wav") -> None:
        remota_id = self._estado.remota_de(sesion_id) or self.iniciar_conversacion(sesion_id)
        if not remota_id:
            return
        try:
            headers_sin_ct = {"api_access_token": self._headers["api_access_token"]}
            with httpx.Client(timeout=self._timeout) as client:
                res = client.post(
                    f"{self._base}/api/v1/accounts/{self._account_id}/conversations/{remota_id}/messages",
                    headers=headers_sin_ct,
                    data={"message_type": "incoming", "content": ""},
                    files={"attachments[]": (nombre, audio_wav, "audio/wav")},
                )
                res.raise_for_status()
        except Exception as exc:  # pragma: no cover - red externa
            log.warning("Error enviando audio a Chatwoot (%s): %s", remota_id, exc)

    def actualizar_contacto(
        self,
        sesion_id: str,
        *,
        nombre: str,
        email: str,
        celular: str,
        atributos: Mapping[str, object] | None = None,
    ) -> None:
        remota_id = self._estado.remota_de(sesion_id)
        if not remota_id:
            return
        try:
            with httpx.Client(timeout=self._timeout) as client:
                if atributos:
                    client.post(
                        f"{self._base}/api/v1/accounts/{self._account_id}/conversations/{remota_id}/custom_attributes",
                        headers=self._headers,
                        json={"custom_attributes": dict(atributos)},
                    )
                res = client.get(
                    f"{self._base}/api/v1/accounts/{self._account_id}/conversations/{remota_id}",
                    headers=self._headers,
                )
                if res.is_success:
                    sender_id = res.json().get("meta", {}).get("sender", {}).get("id")
                    if sender_id:
                        cuerpo: dict[str, object] = {"name": nombre}
                        if email:
                            cuerpo["email"] = email
                        if celular:
                            cuerpo["phone_number"] = celular
                        client.put(
                            f"{self._base}/api/v1/accounts/{self._account_id}/contacts/{sender_id}",
                            headers=self._headers,
                            json=cuerpo,
                        )
        except Exception as exc:  # pragma: no cover - red externa
            log.warning("Error actualizando contacto Chatwoot (%s): %s", remota_id, exc)

    def mensajes_operador(self, sesion_id: str, *, desde: int = 0) -> tuple[list[MensajeOperador], int]:
        return self._estado.entrantes(sesion_id, desde)
