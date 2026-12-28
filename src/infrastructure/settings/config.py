"""src/infrastructure/settings/config.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
import os
import shutil
import subprocess
from collections.abc import Mapping
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

APP_TITLE = "Datamaq API"
STATIC_DIR = os.getenv("STATIC_DIR", "static")
# Recursos versionados con ?v=<hash>: la URL cambia con el contenido, así que se cachean
# un año (web.dev, "Serve static assets with an efficient cache policy").
STATIC_CACHE_SECONDS = int(os.getenv("STATIC_CACHE_SECONDS", "31536000"))
# TTL (segundos) para recursos estáticos SIN versión (?v=): módulos internos
# importados relativamente y assets. Revalidación 304 vía ETag/Last-Modified.
STATIC_MODULE_MAX_AGE = int(os.getenv("STATIC_MODULE_MAX_AGE", "3600"))
# TTL de los textos que genera la app (robots.txt, llms*.txt, security.txt).
TEXT_CACHE_CONTROL = os.getenv("TEXT_CACHE_CONTROL", "public, max-age=3600")
TEMPLATES_DIR = os.getenv("TEMPLATES_DIR", "templates/sitio")
PUBLIC_DIR = os.getenv("PUBLIC_DIR", "public")
DATA_DIR = os.getenv("DATA_DIR", "data")
LOGGER_NAME = "app"
HUMANS_TXT_PATH = os.getenv("HUMANS_TXT_PATH", "static/humans.txt")
LLMS_TXT_PATH = os.getenv("LLMS_TXT_PATH", "static/llms.txt")
LLMS_FULL_TXT_PATH = os.getenv("LLMS_FULL_TXT_PATH", "static/llms-full.txt")
DEBUG = os.getenv("DEBUG", "False").lower() == "true"

# Detección del entorno: production | staging | development
ENVIRONMENT = (
    os.getenv("ENVIRONMENT") or os.getenv("APP_ENV") or os.getenv("ENV") or ("development" if DEBUG else "production")
).lower()

# Staging (www-dev): noindex en todas las respuestas y robots.txt que bloquea todo.
IS_STAGING = (
    ENVIRONMENT in ("staging", "stage")
    or os.getenv("STAGING", "false").lower() == "true"
    or os.getenv("NOINDEX_ALL", "false").lower() == "true"
)
NOINDEX_ALL = IS_STAGING or (os.getenv("NOINDEX_ALL", "false").lower() == "true")

# Frontend Analytics IDs (en staging se suprimen para evitar medición y rastreo)
GOOGLE_ANALYTICS_ID = None if IS_STAGING else os.environ.get("GOOGLE_ANALYTICS_ID", None)
GOOGLE_ADS_ID = None if IS_STAGING else os.environ.get("GOOGLE_ADS_ID", None)
GOOGLE_ADS_CONVERSION_ID = None if IS_STAGING else os.environ.get("GOOGLE_ADS_CONVERSION_ID", None)
GOOGLE_ADS_WHATSAPP_CONVERSION_ID = None if IS_STAGING else os.environ.get("GOOGLE_ADS_WHATSAPP_CONVERSION_ID", None)
CLARITY_ID = None if IS_STAGING else os.environ.get("CLARITY_ID", None)

# SMTP para notificaciones de leads por email
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USERNAME = os.getenv("SMTP_USERNAME", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
NOTIFICATION_EMAIL = os.getenv("NOTIFICATION_EMAIL", "")

# Variables públicas: con `or`, una variable definida pero vacía también cae al valor por defecto.
WHATSAPP_PHONE = os.getenv("WHATSAPP_PHONE") or "541156297160"
WHATSAPP_MESSAGE = os.getenv("WHATSAPP_MESSAGE") or (
    "Hola! Vi tu sitio datamaq.com.ar y quería consultarte sobre servicios de mantenimiento eléctrico industrial."
)
# Flag booleano del widget chatbot determinístico (#185): false = directo (WhatsApp), true = asistido (chatbot).
CHATBOT_MODO_ASISTIDO = os.getenv("CHATBOT_MODO_ASISTIDO", "false").lower() == "true"

# «Asistente IA» propio (#275): apagado no hay botón, CSS ni JS, no se crea su base y su API responde 404.
ASISTENTE_HABILITADO = os.getenv("ASISTENTE_HABILITADO", "false").lower() == "true"

# Chatwoot (CRM y widget de chat, decisión 2026-12-20). Apagado salvo que estén las dos variables:
# sin ellas no se renderiza botón, no se carga script y la CSP queda igual.
CHATWOOT_BASE_URL = (os.getenv("CHATWOOT_BASE_URL") or "").strip().rstrip("/")
CHATWOOT_WEBSITE_TOKEN = (os.getenv("CHATWOOT_WEBSITE_TOKEN") or "").strip()


def chatwoot_habilitado(base_url: str, website_token: str) -> bool:
    """El widget solo existe con las dos variables y una URL http(s)."""
    return bool(website_token) and base_url.startswith(("https://", "http://"))


CHATWOOT_ENABLED = chatwoot_habilitado(CHATWOOT_BASE_URL, CHATWOOT_WEBSITE_TOKEN)


def leer_es_whatsapp(entorno: Mapping[str, str]) -> bool:
    """`ES_WHATSAPP`: "true" (o vacía o ausente) o "false". Cualquier otra cosa impide arrancar."""
    if "CTA_CANAL" in entorno:
        raise RuntimeError('CTA_CANAL ya no se usa: borrala y definí ES_WHATSAPP="true" o "false".')
    valor = entorno.get("ES_WHATSAPP", "")
    if valor not in ("", "true", "false"):
        raise RuntimeError(f'ES_WHATSAPP debe ser "true" o "false", no {valor!r}.')
    return valor != "false"


# Canal de los botones de contacto: WhatsApp (por defecto) o el chat (decisión 2026-12-22).
ES_WHATSAPP = leer_es_whatsapp(os.environ)


# Bot de atención (Agent Bot de Chatwoot). Apagado salvo que estén las cuatro: el webhook responde 404.
CHATWOOT_API_URL = (os.getenv("CHATWOOT_API_URL") or "").strip().rstrip("/")
CHATWOOT_ACCOUNT_ID = (os.getenv("CHATWOOT_ACCOUNT_ID") or "").strip()
CHATWOOT_BOT_TOKEN = (os.getenv("CHATWOOT_BOT_TOKEN") or "").strip()
CHATWOOT_WEBHOOK_SECRET = (os.getenv("CHATWOOT_WEBHOOK_SECRET") or "").strip()
CHAT_BOT_HABILITADO = bool(
    CHATWOOT_API_URL.startswith(("https://", "http://"))
    and CHATWOOT_ACCOUNT_ID
    and CHATWOOT_BOT_TOKEN
    and CHATWOOT_WEBHOOK_SECRET
)
# Panel de chat propio: identificador de la bandeja de tipo API de Chatwoot. Solo lo usa el servidor.
CHATWOOT_INBOX_IDENTIFIER = (os.getenv("CHATWOOT_INBOX_IDENTIFIER") or "").strip()


def chat_propio_habilitado() -> bool:
    """El panel propio reemplaza al widget: exige ES_WHATSAPP en false y la bandeja API configurada."""
    return not ES_WHATSAPP and bool(CHATWOOT_INBOX_IDENTIFIER) and CHATWOOT_API_URL.startswith(("https://", "http://"))


# Pase a una persona si el visitante no contesta. Sin el id numérico de la bandeja no arranca.
CHAT_PASE_INACTIVIDAD_MIN: int = int(os.getenv("CHAT_PASE_INACTIVIDAD_MIN") or "10")
_id_de_bandeja = (os.getenv("CHATWOOT_INBOX_ID") or "").strip()
CHATWOOT_INBOX_ID: int = int(_id_de_bandeja) if _id_de_bandeja.isdecimal() else 0


def chat_pase_habilitado() -> bool:
    """Con los botones en WhatsApp no hace nada, aunque el robot esté configurado."""
    return not ES_WHATSAPP and CHAT_BOT_HABILITADO and CHAT_PASE_INACTIVIDAD_MIN > 0 and CHATWOOT_INBOX_ID > 0


# Bandeja de correo donde cada consulta del formulario abre una conversación. Vacía o 0: apagado.
_id_bandeja_formulario = (os.getenv("CHATWOOT_FORMULARIO_INBOX_ID") or "").strip()
CHATWOOT_FORMULARIO_INBOX_ID: int = int(_id_bandeja_formulario) if _id_bandeja_formulario.isdecimal() else 0


def faltan_para_formulario_en_chatwoot() -> list[str]:
    """Las variables que faltan para usar CHATWOOT_FORMULARIO_INBOX_ID. No depende de ES_WHATSAPP."""
    valores: dict[str, str | bool] = {
        "CHATWOOT_API_URL": CHATWOOT_API_URL.startswith(("https://", "http://")),
        "CHATWOOT_ACCOUNT_ID": CHATWOOT_ACCOUNT_ID,
        "CHATWOOT_BOT_TOKEN": CHATWOOT_BOT_TOKEN,
        "CHATWOOT_INBOX_IDENTIFIER": CHATWOOT_INBOX_IDENTIFIER,
    }
    return [nombre for nombre, valor in valores.items() if not valor]


def formulario_en_chatwoot_habilitado() -> bool:
    return CHATWOOT_FORMULARIO_INBOX_ID > 0 and not faltan_para_formulario_en_chatwoot()


def chat_reemplaza_whatsapp() -> bool:
    """Solo con ES_WHATSAPP en false y un chat configurado (propio o widget); si no, todo sigue yendo a WhatsApp."""
    return not ES_WHATSAPP and (CHATWOOT_ENABLED or chat_propio_habilitado())


BASE_URL = os.getenv("BASE_URL") or "https://datamaq.com.ar"

# SPA de telemetría desacoplada (app.datamaq.com.ar)
APP_DATAMAQ_URL = os.getenv("APP_DATAMAQ_URL") or "https://app.datamaq.com.ar/"

# Persistencia de leads: MySQL en producción, SQLite en desarrollo (.env.example).
DATABASE_URL = os.getenv("DATABASE_URL", "")


def require_database_url() -> str:
    """Devuelve DATABASE_URL o falla. No hay fallback: un archivo SQLite local guardaría leads sin error."""
    if not DATABASE_URL:
        raise RuntimeError(
            "DATABASE_URL no está definida. Definila en .env: mysql+aiomysql://... en producción "
            "o sqlite+aiosqlite:///data/leads.db en desarrollo."
        )
    return DATABASE_URL


def require_public_dir() -> Path:
    """Verifica que el sitio estático esté generado en PUBLIC_DIR antes de arrancar."""
    index_path = Path(PUBLIC_DIR) / "index.html"
    if not index_path.is_file():
        raise RuntimeError(
            f"Sitio estático no generado: falta {index_path}. "
            "Ejecutá './scripts/generar_sitio.sh' antes de iniciar la aplicación."
        )
    return Path(PUBLIC_DIR)


# Telegram para notificaciones instantáneas de leads
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

# Backend de Telemetría e IoT Industrial
TELEMETRY_API_URL = os.getenv(
    "TELEMETRY_API_URL",
    "https://api.datamaq.com.ar" if not DEBUG else "http://localhost:8000",
)
TELEMETRY_WS_URL = os.getenv(
    "TELEMETRY_WS_URL",
    "wss://api.datamaq.com.ar/ws/live" if not DEBUG else "ws://localhost:8000/ws/live",
)

# GA4 Measurement Protocol (Server-Side Conversion Tracking; en staging se suprime)
GA4_MEASUREMENT_ID = None if IS_STAGING else os.getenv("GA4_MEASUREMENT_ID", None)
GA4_API_SECRET = None if IS_STAGING else os.getenv("GA4_API_SECRET", None)

# Datamaq Hub Webhook Ingest
DATAMAQ_HUB_URL = os.getenv("DATAMAQ_HUB_URL", None)
DATAMAQ_HUB_API_KEY = os.getenv("DATAMAQ_HUB_API_KEY", None)

# Rate Limiting para formularios
RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "60"))
RATE_LIMIT_MAX_REQUESTS = int(os.getenv("RATE_LIMIT_MAX_REQUESTS", "3"))
# Proxies de confianza (#228): solo si la conexión viene de uno de estos se leen
# CF-Connecting-IP y X-Forwarded-For. Con cualquier otro peer se usa la IP del socket,
# para que no se pueda esquivar el rate limit rotando esos headers.
TRUSTED_PROXIES: frozenset[str] = frozenset(
    ip.strip() for ip in os.getenv("TRUSTED_PROXIES", "127.0.0.1,::1").split(",") if ip.strip()
)
# /metrics (#228): con token (Authorization: Bearer) o desde loopback sin headers de proxy.
METRICS_TOKEN = os.getenv("METRICS_TOKEN", "")
# /csp-report (#228): tamaño máximo del cuerpo.
CSP_REPORT_MAX_BYTES = int(os.getenv("CSP_REPORT_MAX_BYTES", "16384"))

# Caché HTTP para HTML y Sitemaps
# `no-cache` fuerza revalidación en cada navegación: el HTML siempre se sirve fresco
# (evita servir plantillas viejas cacheadas por CDN/proxy durante horas).
HTML_CACHE_CONTROL = os.getenv(
    "HTML_CACHE_CONTROL",
    "no-cache, must-revalidate",
)

# Cabeceras de Seguridad
HSTS_HEADER = os.getenv("HSTS_HEADER", "max-age=31536000; includeSubDomains")

# Cloudflare Turnstile Anti-bot (Issue #44)
TURNSTILE_SITE_KEY: str | None = os.getenv("TURNSTILE_SITE_KEY", "1x00000000000000000000AA")
TURNSTILE_SECRET_KEY: str | None = os.getenv("TURNSTILE_SECRET_KEY", "1x0000000000000000000000000000000AA")
TURNSTILE_ENABLED: bool = os.getenv("TURNSTILE_ENABLED", "false").lower() == "true" or (
    bool(os.getenv("TURNSTILE_SECRET_KEY")) and ENVIRONMENT in ("staging", "production")
)
turnstile_site_key: str | None = TURNSTILE_SITE_KEY
turnstile_secret_key: str | None = TURNSTILE_SECRET_KEY
turnstile_enabled: bool = TURNSTILE_ENABLED


_logger = logging.getLogger(LOGGER_NAME)


def _get_git_commit_sha() -> str:
    """Obtiene el hash SHA corto del commit actual vía variable de entorno o git."""
    sha = os.getenv("GIT_COMMIT_SHA") or os.getenv("GITHUB_SHA")
    if sha:
        return sha[:7]
    git_bin = shutil.which("git")
    if not git_bin:
        _logger.debug("No se encontró el binario git en PATH; usando fallback 'dev'")
        return "dev"
    try:
        res = subprocess.run(  # noqa: S603  # argumentos fijos de git, sin shell
            [git_bin, "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=2.0,
            check=False,
        )
        if res.returncode == 0 and res.stdout.strip():
            # `--short` alarga la abreviatura cuando crece el repositorio.
            return res.stdout.strip()[:7]
    except (OSError, subprocess.SubprocessError) as exc:
        _logger.debug("No se pudo obtener el SHA de git: %s", exc)
    return "dev"


GIT_COMMIT_SHA = _get_git_commit_sha()

# --- Configuración Outbox Worker (ISO 9001 §8.2.3) ---
OUTBOX_WORKER_ENABLED: bool = os.getenv("OUTBOX_WORKER_ENABLED", "true").lower() in {"true", "1", "yes"}
OUTBOX_WORKER_INTERVAL_S: int = int(os.getenv("OUTBOX_WORKER_INTERVAL_S", "60"))

# --- Retención de claves de envío (deduplicación de reintentos, decisión 2026-11-23) ---
SUBMISSION_KEY_RETENTION_DAYS: int = int(os.getenv("SUBMISSION_KEY_RETENTION_DAYS", "30"))
SUBMISSION_PURGE_INTERVAL_S: int = int(os.getenv("SUBMISSION_PURGE_INTERVAL_S", "86400"))
