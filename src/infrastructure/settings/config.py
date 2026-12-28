"""src/infrastructure/settings/config.py — Variables de entorno del sitio, en un solo lugar."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import logging
import shutil
import subprocess
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path
from typing import Annotated, ClassVar

from pydantic import BeforeValidator, PrivateAttr, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# Solo estos entornos aceptan claves ausentes o de ejemplo; cualquier otro valor se trata como producción.
ENTORNOS_LOCALES = frozenset({"development", "test"})
CLAVES_OBLIGATORIAS = ("DATABASE_URL", "TURNSTILE_SITE_KEY", "TURNSTILE_SECRET_KEY")
# Valores de .env.example. Los de Turnstile son las claves públicas de prueba de Cloudflare: aprueban a cualquiera.
MARCAS_DE_EJEMPLO = ("change-this", "x0000000000000000000", ":PASSWORD@", "sqlite+aiosqlite:///data/leads.db")
# Ruta fija: un timer o una consola pueden ejecutar el código desde otra carpeta.
ARCHIVO_ENV = Path(__file__).resolve().parents[3] / ".env"
_SQLITE = "sqlite+aiosqlite:///"
_ESQUEMAS_WEB = ("https://", "http://")

_logger = logging.getLogger("app")


def _encendido(valor: object) -> bool:
    """Solo "true" enciende: vacío, "1" o cualquier otro texto apagan, sin impedir el arranque."""
    return str(valor).lower() == "true"


def _encendido_amplio(valor: object) -> bool:
    return str(valor).lower() in {"true", "1", "yes"}


def _separar_por_comas(valor: object) -> object:
    return frozenset(p.strip() for p in valor.split(",") if p.strip()) if isinstance(valor, str) else valor


def _sin_espacios(valor: object) -> object:
    return valor.strip() if isinstance(valor, str) else valor


def _url_sin_barra(valor: object) -> object:
    return valor.strip().rstrip("/") if isinstance(valor, str) else valor


def _numero_o_cero(valor: object) -> object:
    if not isinstance(valor, str):
        return valor
    return int(valor) if valor.strip().isdecimal() else 0


def _o(defecto: str) -> BeforeValidator:
    """Una variable definida pero vacía también cae al valor por defecto."""
    return BeforeValidator(lambda valor: valor or defecto)


Interruptor = Annotated[bool, BeforeValidator(_encendido)]
Texto = Annotated[str, BeforeValidator(_sin_espacios)]
UrlBase = Annotated[str, BeforeValidator(_url_sin_barra)]

_TELEFONO = "541156297160"
_MENSAJE = (
    "Hola! Vi tu sitio datamaq.com.ar y quería consultarte sobre servicios de mantenimiento eléctrico industrial."
)
_SITIO = "https://datamaq.com.ar"
_APP = "https://app.datamaq.com.ar/"


def chatwoot_habilitado(base_url: str, website_token: str) -> bool:
    """El widget solo existe con las dos variables y una URL http(s)."""
    return bool(website_token) and base_url.startswith(_ESQUEMAS_WEB)


def leer_es_whatsapp(entorno: Mapping[str, str]) -> bool:
    """`ES_WHATSAPP`: "true" (o vacía o ausente) o "false". Cualquier otra cosa impide arrancar."""
    if "CTA_CANAL" in entorno:
        raise RuntimeError('CTA_CANAL ya no se usa: borrala y definí ES_WHATSAPP="true" o "false".')
    valor = entorno.get("ES_WHATSAPP", "")
    if valor not in ("", "true", "false"):
        raise RuntimeError(f'ES_WHATSAPP debe ser "true" o "false", no {valor!r}.')
    return valor != "false"


def _leer_canal(valor: object) -> object:
    return leer_es_whatsapp({"ES_WHATSAPP": valor}) if isinstance(valor, str) else valor


def _commit_actual(definido: str) -> str:
    """Los 7 primeros caracteres del commit: de la variable de entorno o de git."""
    if definido:
        return definido[:7]
    git_bin = shutil.which("git")
    if not git_bin:
        _logger.debug("No se encontró el binario git en PATH; usando fallback 'dev'")
        return "dev"
    try:
        res = subprocess.run(  # noqa: S603  # argumentos fijos de git, sin shell
            [git_bin, "rev-parse", "HEAD"], capture_output=True, text=True, timeout=2.0, check=False
        )
        if res.returncode == 0 and res.stdout.strip():
            # `--short` alarga la abreviatura cuando crece el repositorio.
            return res.stdout.strip()[:7]
    except (OSError, subprocess.SubprocessError) as exc:
        _logger.debug("No se pudo obtener el SHA de git: %s", exc)
    return "dev"


def _sqlite_del_proyecto(url: str) -> str:
    """Una ruta SQLite relativa parte del proyecto: desde otra carpeta se usaría otra base sin avisar."""
    ruta = url.removeprefix(_SQLITE)
    if ruta == url or not ruta or ruta.startswith(("/", ":memory:", "file:")):
        return url
    return f"{_SQLITE}{ARCHIVO_ENV.parent / ruta}"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ARCHIVO_ENV,
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    APP_TITLE: ClassVar[str] = "Datamaq API"
    LOGGER_NAME: ClassVar[str] = "app"

    # Entorno: production | staging | development | test. APP_ENV y ENV son nombres anteriores de la misma variable.
    ENVIRONMENT: str = ""
    APP_ENV: str = ""
    ENV: str = ""
    DEBUG: Interruptor = False
    # Staging (www-dev): noindex en todas las respuestas y robots.txt que bloquea todo.
    STAGING: Interruptor = False
    NOINDEX_ALL: Interruptor = False
    IS_STAGING: Interruptor = False
    """Calculada (derivar_entorno)."""
    GIT_COMMIT_SHA: str = ""
    GITHUB_SHA: str = ""

    # Carpetas y archivos
    STATIC_DIR: str = "static"
    TEMPLATES_DIR: str = "templates/sitio"
    PUBLIC_DIR: str = "public"
    DATA_DIR: str = "data"
    HUMANS_TXT_PATH: str = "static/humans.txt"
    LLMS_TXT_PATH: str = "static/llms.txt"
    LLMS_FULL_TXT_PATH: str = "static/llms-full.txt"

    # Caché. Recursos versionados con ?v=<hash>: la URL cambia con el contenido, así que se cachean
    # un año (web.dev, "Serve static assets with an efficient cache policy").
    STATIC_CACHE_SECONDS: int = 31536000
    # TTL (segundos) para recursos estáticos SIN versión (?v=): módulos internos
    # importados relativamente y assets. Revalidación 304 vía ETag/Last-Modified.
    STATIC_MODULE_MAX_AGE: int = 3600
    # TTL de los textos que genera la app (robots.txt, llms*.txt, security.txt).
    TEXT_CACHE_CONTROL: str = "public, max-age=3600"
    # `no-cache` fuerza revalidación en cada navegación: el HTML siempre se sirve fresco
    # (evita servir plantillas viejas cacheadas por CDN/proxy durante horas).
    HTML_CACHE_CONTROL: str = "no-cache, must-revalidate"

    # Medición en el navegador y GA4 Measurement Protocol. En staging se suprimen (derivar_medicion_y_telemetria).
    GOOGLE_ANALYTICS_ID: str | None = None
    GOOGLE_ADS_ID: str | None = None
    GOOGLE_ADS_CONVERSION_ID: str | None = None
    GOOGLE_ADS_WHATSAPP_CONVERSION_ID: str | None = None
    CLARITY_ID: str | None = None
    GA4_MEASUREMENT_ID: str | None = None
    GA4_API_SECRET: str | None = None

    # Avisos de consultas por correo y Telegram
    SMTP_HOST: str = "smtp.gmail.com"
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    NOTIFICATION_EMAIL: str = ""
    TELEGRAM_BOT_TOKEN: str = ""
    TELEGRAM_CHAT_ID: str = ""

    # Variables públicas
    WHATSAPP_PHONE: Annotated[str, _o(_TELEFONO)] = _TELEFONO
    WHATSAPP_MESSAGE: Annotated[str, _o(_MENSAJE)] = _MENSAJE
    BASE_URL: Annotated[str, _o(_SITIO)] = _SITIO
    # SPA de telemetría desacoplada (app.datamaq.com.ar)
    APP_DATAMAQ_URL: Annotated[str, _o(_APP)] = _APP
    # Backend de Telemetría e IoT Industrial. Con DEBUG, el local (derivar_medicion_y_telemetria).
    TELEMETRY_API_URL: str = "https://api.datamaq.com.ar"
    TELEMETRY_WS_URL: str = "wss://api.datamaq.com.ar/ws/live"

    # Flag booleano del widget chatbot determinístico (#185): false = directo (WhatsApp), true = asistido (chatbot).
    CHATBOT_MODO_ASISTIDO: Interruptor = False
    # «Asistente IA» propio (#275): apagado no hay botón, CSS ni JS, no se crea su base y su API responde 404.
    ASISTENTE_HABILITADO: Interruptor = False

    # Canal de los botones de contacto: WhatsApp (por defecto) o el chat (decisión 2026-12-22).
    ES_WHATSAPP: Annotated[bool, BeforeValidator(_leer_canal)] = True
    CTA_CANAL: str | None = None
    """Retirada: si está definida, no arranca."""
    # Chatwoot (CRM y widget de chat, decisión 2026-12-20). Apagado salvo que estén las dos variables:
    # sin ellas no se renderiza botón, no se carga script y la CSP queda igual.
    CHATWOOT_BASE_URL: UrlBase = ""
    CHATWOOT_WEBSITE_TOKEN: Texto = ""
    CHATWOOT_ENABLED: Interruptor = False
    """Calculada (derivar_chat)."""
    # Bot de atención (Agent Bot de Chatwoot). Apagado salvo que estén las cuatro: el webhook responde 404.
    CHATWOOT_API_URL: UrlBase = ""
    CHATWOOT_ACCOUNT_ID: Texto = ""
    CHATWOOT_BOT_TOKEN: Texto = ""
    CHATWOOT_WEBHOOK_SECRET: Texto = ""
    CHAT_BOT_HABILITADO: Interruptor = False
    """Calculada (derivar_chat)."""
    # Panel de chat propio: identificador de la bandeja de tipo API de Chatwoot. Solo lo usa el servidor.
    CHATWOOT_INBOX_IDENTIFIER: Texto = ""
    # Pase a una persona si el visitante no contesta. Sin el id numérico de la bandeja no arranca.
    CHAT_PASE_INACTIVIDAD_MIN: Annotated[int, _o("10")] = 10
    CHATWOOT_INBOX_ID: Annotated[int, BeforeValidator(_numero_o_cero)] = 0
    # Bandeja de correo donde cada consulta del formulario abre una conversación. Vacía o 0: apagado.
    CHATWOOT_FORMULARIO_INBOX_ID: Annotated[int, BeforeValidator(_numero_o_cero)] = 0

    # Persistencia de leads: MySQL en producción, SQLite en desarrollo (.env.example).
    DATABASE_URL: str = ""

    # Datamaq Hub Webhook Ingest
    DATAMAQ_HUB_URL: str | None = None
    DATAMAQ_HUB_API_KEY: str | None = None

    # Seguridad. Rate Limiting para formularios
    RATE_LIMIT_WINDOW_SECONDS: int = 60
    RATE_LIMIT_MAX_REQUESTS: int = 3
    # Proxies de confianza (#228): solo si la conexión viene de uno de estos se leen
    # CF-Connecting-IP y X-Forwarded-For. Con cualquier otro peer se usa la IP del socket,
    # para que no se pueda esquivar el rate limit rotando esos headers.
    TRUSTED_PROXIES: Annotated[frozenset[str], NoDecode, BeforeValidator(_separar_por_comas)] = frozenset(
        {"127.0.0.1", "::1"}
    )
    # /metrics (#228): con token (Authorization: Bearer) o desde loopback sin headers de proxy.
    METRICS_TOKEN: str = ""
    # /csp-report (#228): tamaño máximo del cuerpo.
    CSP_REPORT_MAX_BYTES: int = 16384
    HSTS_HEADER: str = "max-age=31536000; includeSubDomains"
    # Cloudflare Turnstile Anti-bot (Issue #44)
    TURNSTILE_SITE_KEY: str = "1x00000000000000000000AA"
    TURNSTILE_SECRET_KEY: str = "1x0000000000000000000000000000000AA"  # noqa: S105  # clave pública de prueba
    TURNSTILE_ENABLED: Interruptor = False

    # Reintentos de avisos (ISO 9001 §8.2.3)
    OUTBOX_WORKER_ENABLED: Annotated[bool, BeforeValidator(_encendido_amplio)] = True
    OUTBOX_WORKER_INTERVAL_S: int = 60
    # Retención de claves de envío (deduplicación de reintentos, decisión 2026-11-23)
    SUBMISSION_KEY_RETENTION_DAYS: int = 30
    SUBMISSION_PURGE_INTERVAL_S: int = 86400

    _entorno_asumido: bool = PrivateAttr(default=False)

    @model_validator(mode="after")
    def derivar_entorno(self) -> Settings:
        definido = self.ENVIRONMENT or self.APP_ENV or self.ENV
        self._entorno_asumido = not definido
        self.ENVIRONMENT = (definido or ("development" if self.DEBUG else "production")).lower()
        self.IS_STAGING = self.ENVIRONMENT in ("staging", "stage") or self.STAGING or self.NOINDEX_ALL
        self.NOINDEX_ALL = self.IS_STAGING
        self.GIT_COMMIT_SHA = _commit_actual(self.GIT_COMMIT_SHA or self.GITHUB_SHA)
        return self

    @model_validator(mode="after")
    def derivar_medicion_y_telemetria(self) -> Settings:
        if self.IS_STAGING:
            self.GOOGLE_ANALYTICS_ID = self.GOOGLE_ADS_ID = self.CLARITY_ID = None
            self.GOOGLE_ADS_CONVERSION_ID = self.GOOGLE_ADS_WHATSAPP_CONVERSION_ID = None
            self.GA4_MEASUREMENT_ID = self.GA4_API_SECRET = None
        if self.DEBUG:
            definidas = self.model_fields_set
            if "TELEMETRY_API_URL" not in definidas:
                self.TELEMETRY_API_URL = "http://localhost:8000"
            if "TELEMETRY_WS_URL" not in definidas:
                self.TELEMETRY_WS_URL = "ws://localhost:8000/ws/live"
        return self

    @model_validator(mode="after")
    def derivar_chat(self) -> Settings:
        if self.CTA_CANAL is not None:
            leer_es_whatsapp({"CTA_CANAL": self.CTA_CANAL})
        self.CHATWOOT_ENABLED = chatwoot_habilitado(self.CHATWOOT_BASE_URL, self.CHATWOOT_WEBSITE_TOKEN)
        claves = (self.CHATWOOT_ACCOUNT_ID, self.CHATWOOT_BOT_TOKEN, self.CHATWOOT_WEBHOOK_SECRET)
        self.CHAT_BOT_HABILITADO = self.CHATWOOT_API_URL.startswith(_ESQUEMAS_WEB) and all(claves)
        return self

    @model_validator(mode="after")
    def exigir_claves_reales(self) -> Settings:
        """Fuera de desarrollo y pruebas, no arranca con claves ausentes o de ejemplo."""
        if self.ENVIRONMENT in ENTORNOS_LOCALES:
            return self
        invalidas = [nombre for nombre in CLAVES_OBLIGATORIAS if not self._tiene_valor_real(nombre)]
        if invalidas:
            raise ValueError(
                f"Falta un valor real para {', '.join(invalidas)} (ENVIRONMENT={self.ENVIRONMENT}). "
                "En desarrollo, copiá .env.example a .env."
            )
        self.TURNSTILE_ENABLED = True
        return self

    def _tiene_valor_real(self, nombre: str) -> bool:
        valor = str(getattr(self, nombre)).strip()
        return bool(valor) and not any(marca in valor for marca in MARCAS_DE_EJEMPLO)

    def describir_entorno(self) -> str:
        """Para el registro de arranque."""
        return f"{self.ENVIRONMENT} (asumido: falta ENVIRONMENT)" if self._entorno_asumido else self.ENVIRONMENT

    def chat_propio_habilitado(self) -> bool:
        """El panel propio reemplaza al widget: exige ES_WHATSAPP en false y la bandeja API configurada."""
        bandeja = bool(self.CHATWOOT_INBOX_IDENTIFIER) and self.CHATWOOT_API_URL.startswith(_ESQUEMAS_WEB)
        return not self.ES_WHATSAPP and bandeja

    def chat_pase_habilitado(self) -> bool:
        """Con los botones en WhatsApp no hace nada, aunque el robot esté configurado."""
        configurado = self.CHAT_BOT_HABILITADO and self.CHAT_PASE_INACTIVIDAD_MIN > 0 and self.CHATWOOT_INBOX_ID > 0
        return not self.ES_WHATSAPP and configurado

    def faltan_para_formulario_en_chatwoot(self) -> list[str]:
        """Las variables que faltan para usar CHATWOOT_FORMULARIO_INBOX_ID. No depende de ES_WHATSAPP."""
        valores: dict[str, str | bool] = {
            "CHATWOOT_API_URL": self.CHATWOOT_API_URL.startswith(_ESQUEMAS_WEB),
            "CHATWOOT_ACCOUNT_ID": self.CHATWOOT_ACCOUNT_ID,
            "CHATWOOT_BOT_TOKEN": self.CHATWOOT_BOT_TOKEN,
            "CHATWOOT_INBOX_IDENTIFIER": self.CHATWOOT_INBOX_IDENTIFIER,
        }
        return [nombre for nombre, valor in valores.items() if not valor]

    def formulario_en_chatwoot_habilitado(self) -> bool:
        return self.CHATWOOT_FORMULARIO_INBOX_ID > 0 and not self.faltan_para_formulario_en_chatwoot()

    def chat_reemplaza_whatsapp(self) -> bool:
        """Solo con ES_WHATSAPP en false y un chat configurado (propio o widget); si no, todo sigue yendo a WhatsApp."""
        return not self.ES_WHATSAPP and (self.CHATWOOT_ENABLED or self.chat_propio_habilitado())

    def require_database_url(self) -> str:
        """Devuelve DATABASE_URL o falla. No hay fallback: un archivo SQLite local guardaría leads sin error."""
        if not self.DATABASE_URL:
            raise RuntimeError(
                "DATABASE_URL no está definida. Definila en .env: mysql+aiomysql://... en producción "
                "o sqlite+aiosqlite:///data/leads.db en desarrollo."
            )
        return _sqlite_del_proyecto(self.DATABASE_URL)

    def require_public_dir(self) -> Path:
        """Verifica que el sitio estático esté generado en PUBLIC_DIR antes de arrancar."""
        index_path = Path(self.PUBLIC_DIR) / "index.html"
        if not index_path.is_file():
            raise RuntimeError(
                f"Sitio estático no generado: falta {index_path}. "
                "Ejecutá './scripts/generar_sitio.sh' antes de iniciar la aplicación."
            )
        return Path(self.PUBLIC_DIR)


@lru_cache
def get_settings() -> Settings:
    return Settings()


config = get_settings()
