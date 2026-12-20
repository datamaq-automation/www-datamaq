"""src/adapters/leads/gateways/telegram_formato.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from datetime import UTC, datetime, timedelta, timezone
from typing import Any
from urllib.parse import urlparse

# Argentina no aplica horario de verano: un offset fijo alcanza y evita depender
# de la base tzdata del sistema.
ART = timezone(timedelta(hours=-3))

# Valores centinela que las rutas y el frontend usan cuando no hay dato real.
_SIN_DATO: frozenset[str] = frozenset({"", "no especificada", "no especificado", "none", "unknown", "null"})

# Elementos por defecto: si el clic viene de estos, el dato no aporta nada al mensaje.
_ELEMENTOS_POR_DEFECTO: frozenset[str] = frozenset({"Botón Flotante (FAB)", "Enlace Directo"})

# Qué significa realmente "Directo" cuando el navegador no mandó referrer.
_DIRECTO_SIN_REFERRER = "Directo — sin referrer (probable app de WhatsApp, ficha de Google o URL guardada)"


def _tiene_dato(valor: Any) -> bool:
    """Indica si un campo del payload trae información aprovechable."""
    return bool(valor) and str(valor).strip().lower() not in _SIN_DATO


def parse_device_info(user_agent: str | None) -> str:
    """Extrae un resumen legible del dispositivo y navegador a partir del User-Agent."""
    if not user_agent or user_agent in {"No especificado", "unknown", "None"}:
        return "Dispositivo no identificado"
    ua = user_agent.lower()
    if "iphone" in ua:
        device = "iPhone"
    elif "ipad" in ua:
        device = "iPad"
    elif "android" in ua:
        device = "Android Mobile" if "mobi" in ua else "Android Tablet"
    elif "mobi" in ua:
        device = "Mobile"
    else:
        device = "Desktop"

    browser = "Navegador Web"
    if "edg" in ua:
        browser = "Edge"
    elif "chrome" in ua or "crios" in ua:
        browser = "Chrome"
    elif "safari" in ua:
        browser = "Safari"
    elif "firefox" in ua or "fxios" in ua:
        browser = "Firefox"

    os_name = ""
    if "windows" in ua:
        os_name = "Windows"
    elif device == "Desktop" and ("macintosh" in ua or "mac os" in ua):
        # Los UA de iPhone/iPad incluyen "like Mac OS X": sin este guard un iPhone
        # se reportaba como macOS.
        os_name = "macOS"
    elif "linux" in ua and "android" not in ua:
        os_name = "Linux"

    if os_name:
        return f"{device} ({browser} / {os_name})"
    return f"{device} ({browser})"


def detect_in_app_browser(user_agent: str | None) -> str | None:
    """Detecta si el clic proviene de un navegador embebido (in-app browser) de Instagram o Facebook/Messenger.

    Limitación conocida: no detecta el navegador de sistema de WhatsApp (no deja marca en el
    User-Agent) y, desde iOS 26, algunas versiones de Facebook ya no incluyen los tokens FBAN/FBAV.
    """
    if not user_agent:
        return None
    ua_lower = user_agent.lower()
    if "instagram" in ua_lower:
        return "Instagram"
    if "fban" in ua_lower or "fbav" in ua_lower or "fb_iab" in ua_lower:
        return "Facebook/Messenger"
    return None


def format_cookie_status(consent: str | None) -> str:
    """Formatea el estado de consentimiento de cookies para el diagnóstico interno.

    Ya no se incluye en el mensaje de Telegram: indica si habrá sesión en Clarity/GA4,
    que es telemetría propia y no cambia ninguna decisión comercial. Se conserva para
    los logs y para el reporte de leads.
    """
    if consent == "accepted":
        return "✅ Aceptadas (Sesión en Clarity & GA4)"
    elif consent == "rejected":
        return "❌ Rechazadas (Solo telemetría directa)"
    return "⏳ No respondido / Pendiente (Solo telemetría directa)"


def format_local_time(moment: datetime | None = None) -> str:
    """Devuelve la hora local de Argentina en formato HH:MM."""
    ahora = moment or datetime.now(tz=ART)
    if ahora.tzinfo is None:
        ahora = ahora.replace(tzinfo=UTC)
    return ahora.astimezone(ART).strftime("%H:%M")


def referrer_host(raw_referrer: str | None) -> str | None:
    """Extrae el host del referrer crudo, sin `www.`. None si no hay referrer utilizable."""
    if not _tiene_dato(raw_referrer):
        return None
    try:
        host = urlparse(str(raw_referrer).strip()).hostname
    except ValueError:
        return None
    if not host:
        return None
    return host[4:] if host.startswith("www.") else host


def shorten_page(page_location: str | None) -> str:
    """Reduce la URL de la página a su path, que es el dato que identifica la landing."""
    if not _tiene_dato(page_location):
        return "—"
    valor = str(page_location).strip()
    try:
        parsed = urlparse(valor)
    except ValueError:
        return valor
    if not parsed.netloc:
        return valor
    return parsed.path or "/"


def describe_origin(
    traffic_source: str | None,
    raw_referrer: str | None = None,
    user_agent: str | None = None,
    utm_source: str | None = None,
    utm_medium: str | None = None,
    utm_campaign: str | None = None,
    gclid: str | None = None,
) -> str:
    """Construye una línea de origen que dice lo que realmente se sabe.

    `🌐 Tráfico Directo` es el bucket de descarte del clasificador del navegador
    (`atribucion/arranque.js`): se cae ahí cuando no hubo UTM ni gclid, el referrer no
    matcheó ninguna regla y no había atribución previa guardada. Cuando eso pasa, esta
    función prefiere mostrar el referrer crudo —que el frontend ya envía y hasta ahora
    se descartaba— o nombrar las causas probables, en lugar de repetir "Directo".
    """
    host = referrer_host(raw_referrer)
    in_app = detect_in_app_browser(user_agent)
    fuente = str(traffic_source).strip() if _tiene_dato(traffic_source) else ""
    es_directo = not fuente or "directo" in fuente.lower() or "desconocido" in fuente.lower()

    if es_directo:
        if in_app:
            base = f"📲 Abierto desde {in_app}"
        elif host:
            base = f"🔗 Referido desde {host} (sin clasificar)"
        else:
            base = _DIRECTO_SIN_REFERRER
    else:
        base = fuente
        if host and host not in base:
            base += f" · referrer: {host}"

    detalles: list[str] = []
    if _tiene_dato(utm_campaign) and str(utm_campaign) not in base:
        detalles.append(f"Campaña: {utm_campaign}")
    if _tiene_dato(utm_source) and str(utm_source).lower() not in base.lower():
        medio = f"/{utm_medium}" if _tiene_dato(utm_medium) else ""
        detalles.append(f"utm: {utm_source}{medio}")
    if _tiene_dato(gclid):
        detalles.append("gclid ✓")

    return base + (" — " + " · ".join(detalles) if detalles else "")
