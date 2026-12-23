"""src/infrastructure/composicion/chat.py — Arma el bot de atención por chat. Sin FastAPI."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

from src.adapters.asistente.gateways.faq_yaml import cargar_faq, cargar_textos
from src.adapters.chat.controllers.chat_web_controller import ChatWebController
from src.adapters.chat.controllers.webhook_controller import ChatwootWebhookController
from src.adapters.chat.gateways.bandeja_gateway import BandejaGateway
from src.adapters.chat.gateways.chatwoot_gateway import ChatwootGateway
from src.adapters.chat.gateways.conocimiento_faq import ConocimientoFaq
from src.adapters.chat.gateways.responder_con_preguntas import ResponderConPreguntas
from src.adapters.chat.gateways.responder_por_reglas import ResponderPorReglas
from src.application.chat.use_cases.atender_mensaje import AtenderMensaje
from src.application.content.use_cases.data_service import DataService
from src.domain.chat.ports import ResponderGateway
from src.domain.chat.value_objects.cobertura import Cobertura
from src.domain.chat.value_objects.horario import leer_horario
from src.infrastructure.composicion.leads import crear_submit_lead, get_lead_repository, get_notification_gateway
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
    horario = leer_horario(config.CHAT_HORARIO_ATENCION)
    if config.CHAT_HORARIO_ATENCION and horario is None:
        logger.warning("[Chat] CHAT_HORARIO_ATENCION no se pudo leer; se responde «a la brevedad».")
    atender = AtenderMensaje(
        responder=crear_responder(),
        conversaciones=ChatwootGateway(
            config.CHATWOOT_API_URL, config.CHATWOOT_ACCOUNT_ID, config.CHATWOOT_BOT_TOKEN, logger
        ),
        submit_lead=crear_submit_lead(get_lead_repository(), get_notification_gateway()),
        horario=horario,
        ahora=lambda: datetime.now(UTC),
    )
    return ChatwootWebhookController(config.CHATWOOT_WEBHOOK_SECRET, atender, logger)


def crear_chat_web() -> ChatWebController | None:
    """None si el panel propio está apagado (`config.chat_propio_habilitado`)."""
    if not config.chat_propio_habilitado():
        return None
    return ChatWebController(BandejaGateway(config.CHATWOOT_API_URL, config.CHATWOOT_INBOX_IDENTIFIER, logger))
