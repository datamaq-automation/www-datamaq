"""src/infrastructure/composicion/asistente.py — Composición del asistente conversacional DataMaq."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

from fastapi import APIRouter

from src.adapters.asistente.controllers.decision_agent_bot import PoliticaWhatsApp
from src.adapters.asistente.gateways.agent_bot_http import AgentBotHttpGateway
from src.adapters.asistente.gateways.chatwoot_http import ChatwootHttpGateway
from src.adapters.asistente.gateways.faq_yaml import cargar_faq, cargar_intenciones, cargar_textos
from src.adapters.asistente.gateways.tarifas_yaml import TarifasYamlGateway
from src.application.asistente.use_cases.clasificar_audio import ClasificarAudioUseCase
from src.application.asistente.use_cases.conversar import ConversarUseCase
from src.application.asistente.use_cases.registrar_lead import RegistrarLeadAsistenteUseCase
from src.domain.asistente.ports import CanalChatwootGateway, ResponderAgentBotGateway
from src.domain.asistente.services.hmm import ClasificadorHMM
from src.domain.asistente.services.ngrams import ClasificadorNGrams
from src.infrastructure.composicion.leads import crear_submit_lead, get_lead_repository, get_notification_gateway
from src.infrastructure.fastapi.routers.asistente.api import ConfigRouterAsistente, crear_router_asistente
from src.infrastructure.persistence.repositories.asistente_repository import (
    SqliteConversacionesRepository,
    SqliteEstadoChatwootRepository,
)
from src.infrastructure.settings.config import config


def _construir_chatwoot(
    estado_cw: SqliteEstadoChatwootRepository,
) -> tuple[CanalChatwootGateway | None, ResponderAgentBotGateway | None]:
    if not (config.CHATWOOT_API_URL and config.CHATWOOT_ACCOUNT_ID and config.CHATWOOT_BOT_TOKEN):
        return (None, None)
    agente = AgentBotHttpGateway(
        base_url=config.CHATWOOT_API_URL,
        account_id=config.CHATWOOT_ACCOUNT_ID,
        bot_token=config.CHATWOOT_BOT_TOKEN,
    )
    inbox_id = getattr(config, "CHATWOOT_INBOX_ID", "") or "1"
    canal = ChatwootHttpGateway(
        base_url=config.CHATWOOT_API_URL,
        api_token=config.CHATWOOT_BOT_TOKEN,
        account_id=config.CHATWOOT_ACCOUNT_ID,
        inbox_id=str(inbox_id),
        estado=estado_cw,
    )
    return (canal, agente)


def _politica_whatsapp() -> PoliticaWhatsApp:
    return PoliticaWhatsApp(
        motivos=frozenset({"pide_persona", "no_entiende", "max_mensajes"}),
        enlace=lambda ses, mot: (
            f"https://wa.me/{config.WHATSAPP_PHONE}?text="
            f"{quote(f'Hola Agustín, vengo del asistente web (sesión {ses[:8]}, motivo: {mot}).')}"
        ),
    )


@lru_cache(maxsize=1)
def obtener_router_asistente() -> APIRouter:
    """Construye y cachea el APIRouter del asistente con sus dependencias reales."""
    data_dir = Path(config.DATA_DIR)
    ruta_db = data_dir / "asistente.db"

    repo_conv = SqliteConversacionesRepository(ruta_db)
    estado_cw = SqliteEstadoChatwootRepository(ruta_db)
    catalogo = TarifasYamlGateway(data_dir / "content/planes.yaml").catalogo()
    ejemplos = cargar_intenciones(data_dir / "asistente/intenciones.yaml")

    conversar = ConversarUseCase(
        repo_conv,
        catalogo=catalogo,
        ahora=lambda: datetime.now(UTC),
        faq=cargar_faq(data_dir / "asistente/faq.yaml"),
        clasificador_ngrams=ClasificadorNGrams.entrenar(ejemplos) if ejemplos else None,
    )
    registrar_lead = RegistrarLeadAsistenteUseCase(
        repo_conv,
        crear_submit_lead(get_lead_repository(), get_notification_gateway()),
        ahora=lambda: datetime.now(UTC),
    )
    chatwoot, agente_bot = _construir_chatwoot(estado_cw)
    cfg = ConfigRouterAsistente(
        conversar=conversar,
        textos=cargar_textos(data_dir / "asistente/texts.yaml"),
        registrar_lead=registrar_lead,
        clasificar_audio=ClasificarAudioUseCase(ClasificadorHMM(modelos={})),
        chatwoot=chatwoot,
        agente_bot=agente_bot,
        secreto_webhook=config.CHATWOOT_WEBHOOK_SECRET,
        politica=_politica_whatsapp(),
    )
    return crear_router_asistente(cfg)
