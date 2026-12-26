"""src/infrastructure/composicion/chat.py — Arma el bot de atención por chat. Sin FastAPI."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

from src.adapters.asistente.gateways.faq_yaml import cargar_faq, cargar_textos
from src.adapters.chat.controllers.chat_web_controller import ChatWebController
from src.adapters.chat.controllers.webhook_controller import ChatwootWebhookController
from src.adapters.chat.gateways.aviso_por_correo import AvisoPorCorreo
from src.adapters.chat.gateways.bandeja_gateway import BandejaGateway
from src.adapters.chat.gateways.chatwoot_gateway import ChatwootGateway
from src.adapters.chat.gateways.comprobacion import POR_COMPROBAR, ComprobacionChatwoot
from src.adapters.chat.gateways.conocimiento_faq import ConocimientoFaq
from src.adapters.chat.gateways.responder_con_preguntas import ResponderConPreguntas
from src.adapters.chat.gateways.responder_por_reglas import ResponderPorReglas, contacto_sin_robot
from src.application.chat.use_cases.atender_falla import AtenderFalla
from src.application.chat.use_cases.atender_mensaje import AtenderMensaje
from src.application.chat.use_cases.registrar_sin_chat import RegistrarSinChat
from src.application.content.use_cases.data_service import DataService
from src.domain.chat.ports import ResponderGateway
from src.domain.chat.value_objects.cobertura import Cobertura
from src.infrastructure.composicion.leads import (
    crear_correo,
    crear_submit_lead,
    get_lead_repository,
    get_notification_gateway,
)
from src.infrastructure.composicion.segundo_plano import segundo_plano
from src.infrastructure.settings import config
from src.infrastructure.settings.logger import setup_logger

logger = setup_logger(config.LOGGER_NAME, debug=config.DEBUG)


def crear_responder() -> ResponderGateway:
    """Flujo guiado, con las preguntas frecuentes de data/asistente/."""
    carpeta = Path(config.DATA_DIR) / "asistente"
    conocimiento = ConocimientoFaq(cargar_faq(carpeta / "faq.yaml"), cargar_textos(carpeta / "texts.yaml"))
    datos = DataService(data_dir=str(config.DATA_DIR))
    cobertura = Cobertura(tuple(datos.get_lugares_atendidos()), tuple(datos.get_lugares_lejanos()))
    return ResponderConPreguntas(ResponderPorReglas(config.WHATSAPP_PHONE), conocimiento, cobertura)


@lru_cache(maxsize=1)
def obtener_controlador_chat() -> ChatwootWebhookController | None:
    """None si el bot está apagado: faltan variables de entorno de Chatwoot."""
    if not config.CHAT_BOT_HABILITADO:
        return None
    conversaciones = ChatwootGateway(
        config.CHATWOOT_API_URL, config.CHATWOOT_ACCOUNT_ID, config.CHATWOOT_BOT_TOKEN, logger
    )
    atender = AtenderMensaje(
        responder=crear_responder(),
        conversaciones=conversaciones,
        submit_lead=crear_submit_lead(get_lead_repository(), get_notification_gateway(), segundo_plano.lanzar),
        ahora=lambda: datetime.now(UTC),
    )
    falla = AtenderFalla(conversaciones, AvisoPorCorreo(crear_correo()), ahora=lambda: datetime.now(UTC))
    return ChatwootWebhookController(config.CHATWOOT_WEBHOOK_SECRET, atender, falla, logger)


def crear_chat_web() -> ChatWebController | None:
    """None si el panel propio está apagado (`config.chat_propio_habilitado`)."""
    if not config.chat_propio_habilitado():
        return None
    submit_lead = crear_submit_lead(get_lead_repository(), get_notification_gateway(), segundo_plano.lanzar)
    return ChatWebController(
        BandejaGateway(config.CHATWOOT_API_URL, config.CHATWOOT_INBOX_IDENTIFIER, logger),
        RegistrarSinChat(contacto_sin_robot, submit_lead),
    )


async def _problemas_del_chat() -> list[str]:
    if not config.CHAT_BOT_HABILITADO:
        nombres = ("CHATWOOT_ACCOUNT_ID", "CHATWOOT_BOT_TOKEN", "CHATWOOT_WEBHOOK_SECRET")
        faltan = [nombre for nombre in nombres if not getattr(config, nombre)]
        return [f"el panel se ve pero el robot está apagado: falta {', '.join(faltan)}"]
    problemas = [] if crear_correo() else ["no hay correo configurado: si el robot falla, nadie recibe el aviso"]
    comprobacion = ComprobacionChatwoot(
        config.CHATWOOT_API_URL,
        config.CHATWOOT_ACCOUNT_ID,
        config.CHATWOOT_BOT_TOKEN,
        config.CHATWOOT_INBOX_IDENTIFIER,
    )
    return problemas + await comprobacion.problemas()


async def comprobar_chat() -> None:
    """Al arrancar, con el chat encendido. Solo registra: un chat mal configurado no puede bajar la web."""
    if not config.chat_propio_habilitado():
        return
    try:
        problemas = await _problemas_del_chat()
    except Exception as exc:  # noqa: BLE001
        problemas = [f"no se pudo comprobar la configuración ({type(exc).__name__})"]
    for problema in problemas:
        logger.error("[Chat] CONFIGURACIÓN: %s", problema)
    if problemas:
        logger.info("[Chat] %s", POR_COMPROBAR)
    else:
        logger.info(
            "[Chat] Configuración comprobada: token y canal válidos; correo de aviso cargado. %s", POR_COMPROBAR
        )
