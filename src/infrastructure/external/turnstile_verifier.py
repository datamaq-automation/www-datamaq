"""src/infrastructure/external/turnstile_verifier.py — Verificador de Cloudflare Turnstile."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
from typing import Any

import httpx

from src.infrastructure.settings.config import config

logger = logging.getLogger(config.LOGGER_NAME)

CLOUDFLARE_SITEVERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"


async def _call_cloudflare_api(payload: dict[str, Any]) -> bool:
    """Envía la petición a Cloudflare siteverify y evalúa el resultado."""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.post(CLOUDFLARE_SITEVERIFY_URL, data=payload)
            if response.status_code != 200:
                logger.warning(
                    "[Turnstile] Error HTTP %d desde Cloudflare siteverify.",
                    response.status_code,
                )
                return False

            data: dict[str, Any] = response.json()
            is_success = bool(data.get("success", False))
            if not is_success:
                logger.warning("[Turnstile] Rechazado por Cloudflare: %s", data.get("error-codes"))
            return is_success
    except httpx.TimeoutException:
        logger.exception("[Turnstile] Timeout al conectar con Cloudflare siteverify.")
        return False
    except Exception as exc:
        logger.exception("[Turnstile] Excepción no controlada durante verificación: %s", type(exc).__name__)
        return False


async def verificar_token(token: str | None, remote_ip: str | None = None) -> bool:
    """Verifica un token de Cloudflare Turnstile contra la API siteverify.

    - Si TURNSTILE_ENABLED es False o no hay secret key: retorna True (bypass seguro).
    - Si está habilitado y el token está vacío: retorna False.
    - Si la API responde success: true: retorna True.
    """
    if not config.TURNSTILE_ENABLED or not config.TURNSTILE_SECRET_KEY:
        return True

    if not token or not token.strip():
        logger.warning("[Turnstile] Token ausente o vacío con Turnstile habilitado.")
        return False

    payload: dict[str, Any] = {
        "secret": config.TURNSTILE_SECRET_KEY,
        "response": token.strip(),
    }
    if remote_ip:
        payload["remoteip"] = remote_ip

    return await _call_cloudflare_api(payload)
