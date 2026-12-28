"""src/adapters/leads/gateways/telegram_formato.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from datetime import UTC, datetime, timedelta, timezone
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

# Marcas del User-Agent, de la más específica a la más general.
_EQUIPOS = ((("iphone",), "iPhone"), (("ipad",), "iPad"), (("android",), "Android Tablet"), (("mobi",), "Mobile"))
_NAVEGADORES = (
    (("edg",), "Edge"),
    (("chrome", "crios"), "Chrome"),
    (("safari",), "Safari"),
    (("firefox", "fxios"), "Firefox"),
)


def _tiene_dato(valor: object) -> bool:
    """Indica si un campo del payload trae información aprovechable."""
    return bool(valor) and str(valor).strip().lower() not in _SIN_DATO


def _buscar(ua: str, reglas: tuple[tuple[tuple[str, ...], str], ...], por_defecto: str) -> str:
    """Nombre de la primera regla con alguna de sus marcas en el User-Agent. El orden importa."""
    return next((nombre for marcas, nombre in reglas if any(marca in ua for marca in marcas)), por_defecto)


def _sistema_operativo(ua: str, device: str) -> str:
    if "windows" in ua:
        return "Windows"
    # Los UA de iPhone/iPad incluyen "like Mac OS X": sin mirar el equipo, un iPhone se reportaba como macOS.
    if device == "Desktop" and ("macintosh" in ua or "mac os" in ua):
        return "macOS"
    return "Linux" if "linux" in ua and "android" not in ua else ""


def parse_device_info(user_agent: str | None) -> str:
    """Extrae un resumen legible del dispositivo y navegador a partir del User-Agent."""
    if not user_agent or user_agent in {"No especificado", "unknown", "None"}:
        return "Dispositivo no identificado"
    ua = user_agent.lower()
    device = _buscar(ua, _EQUIPOS, "Desktop")
    if device == "Android Tablet" and "mobi" in ua:
        device = "Android Mobile"
    browser = _buscar(ua, _NAVEGADORES, "Navegador Web")
    os_name = _sistema_operativo(ua, device)
    return f"{device} ({browser} / {os_name})" if os_name else f"{device} ({browser})"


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


def format_local_datetime(moment: datetime) -> str:
    """Fecha y hora de Argentina, para lo que no pasó recién: «28/12 a las 15:04»."""
    local = moment if moment.tzinfo else moment.replace(tzinfo=UTC)
    return local.astimezone(ART).strftime("%d/%m a las %H:%M")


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


def _base_del_origen(fuente: str, host: str | None, in_app: str | None) -> str:
    """Lo que se sabe de la fuente; si es "directo", el navegador embebido, el referrer o las causas probables."""
    if fuente and "directo" not in fuente.lower() and "desconocido" not in fuente.lower():
        return f"{fuente} · referrer: {host}" if host and host not in fuente else fuente
    if in_app:
        return f"📲 Abierto desde {in_app}"
    return f"🔗 Referido desde {host} (sin clasificar)" if host else _DIRECTO_SIN_REFERRER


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
    fuente = str(traffic_source).strip() if _tiene_dato(traffic_source) else ""
    base = _base_del_origen(fuente, referrer_host(raw_referrer), detect_in_app_browser(user_agent))

    detalles: list[str] = []
    if _tiene_dato(utm_campaign) and str(utm_campaign) not in base:
        detalles.append(f"Campaña: {utm_campaign}")
    if _tiene_dato(utm_source) and str(utm_source).lower() not in base.lower():
        medio = f"/{utm_medium}" if _tiene_dato(utm_medium) else ""
        detalles.append(f"utm: {utm_source}{medio}")
    if _tiene_dato(gclid):
        detalles.append("gclid ✓")

    return base + (" — " + " · ".join(detalles) if detalles else "")
