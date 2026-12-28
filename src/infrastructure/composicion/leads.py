"""src/infrastructure/composicion/leads.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

# Arma el caso de uso de leads y sus puertos. Sin FastAPI: lo usan las rutas web
# y cualquier otra entrada (por ejemplo, el bot de chat).

from src.adapters.leads.gateways.chatwoot_crm_gateway import ChatwootCrmGateway
from src.adapters.leads.gateways.composite_gateway import CompositeNotificationGateway
from src.adapters.leads.gateways.datamaq_hub_gateway import DatamaqHubGateway
from src.adapters.leads.gateways.email_notification_gateway import (
    ConsoleNotificationGateway,
    EmailNotificationGateway,
)
from src.adapters.leads.gateways.ga4_measurement_gateway import GA4MeasurementGateway
from src.adapters.leads.gateways.telegram_notification_gateway import (
    TelegramNotificationGateway,
)
from src.application.leads.use_cases.abrir_conversaciones import AbrirConversaciones
from src.application.leads.use_cases.anonimizar_leads import AnonimizarLeadsUseCase
from src.application.leads.use_cases.outbox_processor import OutboxNotificationProcessor
from src.application.leads.use_cases.submit_lead import Diferir, SubmitLeadUseCase
from src.domain.leads.ports import LeadRepository, NotificationGateway
from src.infrastructure.persistence.repositories.consultas_crm_repository import ConsultasCrmRepositorySQL
from src.infrastructure.persistence.repositories.lead_repository_mysql import (
    LeadRepositorySQL,
    cerrar_engine,
    engine_compartido,
)
from src.infrastructure.settings import config
from src.infrastructure.settings.logger import setup_logger

logger = setup_logger(config.LOGGER_NAME, debug=config.DEBUG)


def get_lead_repository() -> LeadRepository:
    return LeadRepositorySQL()


async def cerrar_persistencia() -> None:
    """Libera las conexiones a la base al terminar un comando."""
    await cerrar_engine()


def crear_correo() -> EmailNotificationGateway | None:
    """None si faltan las variables de SMTP."""
    if not (config.SMTP_USERNAME and config.SMTP_PASSWORD and config.NOTIFICATION_EMAIL):
        return None
    return EmailNotificationGateway(
        host=config.SMTP_HOST,
        port=config.SMTP_PORT,
        username=config.SMTP_USERNAME,
        password=config.SMTP_PASSWORD,
        to_email=config.NOTIFICATION_EMAIL,
        base_url=config.BASE_URL,
        logger=logger,
    )


def get_notification_gateway() -> NotificationGateway:
    active_gateways: list[NotificationGateway] = []

    correo = crear_correo()
    if correo is not None:
        active_gateways.append(correo)

    if config.TELEGRAM_BOT_TOKEN and config.TELEGRAM_CHAT_ID:
        active_gateways.append(
            TelegramNotificationGateway(
                bot_token=config.TELEGRAM_BOT_TOKEN,
                chat_id=config.TELEGRAM_CHAT_ID,
                notification_email=config.NOTIFICATION_EMAIL,
                logger=logger,
            )
        )

    if config.GA4_MEASUREMENT_ID and config.GA4_API_SECRET and not (config.IS_STAGING or config.NOINDEX_ALL):
        active_gateways.append(
            GA4MeasurementGateway(
                measurement_id=config.GA4_MEASUREMENT_ID,
                api_secret=config.GA4_API_SECRET,
                base_url=config.BASE_URL,
                logger=logger,
            )
        )

    if config.DATAMAQ_HUB_URL:
        active_gateways.append(
            DatamaqHubGateway(
                hub_url=config.DATAMAQ_HUB_URL,
                api_key=config.DATAMAQ_HUB_API_KEY,
                logger=logger,
            )
        )

    if not active_gateways:
        logger.info(
            "[dependencies] Ningún canal de notificación configurado (SMTP/Telegram/GA4/Hub) — "
            "usando ConsoleNotificationGateway para desarrollo local."
        )
        return ConsoleNotificationGateway(logger=logger)

    if len(active_gateways) == 1:
        return active_gateways[0]

    return CompositeNotificationGateway(active_gateways, logger=logger)


def crear_submit_lead(
    repository: LeadRepository,
    notification_gateway: NotificationGateway,
    diferir: Diferir | None = None,
    *,
    abrir_conversacion: bool = False,
) -> SubmitLeadUseCase:
    """Recibe los puertos ya armados, para que cada entrada decida cómo obtenerlos y si espera los avisos.

    `abrir_conversacion` es solo del formulario: las consultas del chat ya tienen la suya."""
    return SubmitLeadUseCase(
        repository=repository,
        notification_gateway=notification_gateway,
        diferir=diferir,
        abrir_conversacion=abrir_conversacion,
    )


def crear_abrir_conversaciones() -> AbrirConversaciones | None:
    """None si está apagado (`config.formulario_en_chatwoot_habilitado`)."""
    if not config.formulario_en_chatwoot_habilitado():
        if config.CHATWOOT_FORMULARIO_INBOX_ID:
            faltan = ", ".join(config.faltan_para_formulario_en_chatwoot())
            logger.error("[CRM] CONFIGURACIÓN: el formulario no abre conversaciones, falta %s", faltan)
        return None
    crm = ChatwootCrmGateway(
        config.CHATWOOT_API_URL,
        config.CHATWOOT_ACCOUNT_ID,
        config.CHATWOOT_BOT_TOKEN,
        config.CHATWOOT_INBOX_IDENTIFIER,
        config.CHATWOOT_FORMULARIO_INBOX_ID,
    )
    return AbrirConversaciones(ConsultasCrmRepositorySQL(engine_compartido()), crm)


def get_outbox_processor() -> OutboxNotificationProcessor:
    """Procesador de reintentos para alertas outbox (ISO 9001 §8.2.3)."""
    return OutboxNotificationProcessor(
        repository=get_lead_repository(),
        notification_gateway=get_notification_gateway(),
    )


def crear_anonimizar_leads() -> AnonimizarLeadsUseCase:
    """Caso de uso de conservación (24 meses / 10 años), para el comando que programa DevOps."""
    return AnonimizarLeadsUseCase(repository=get_lead_repository())
