"""tests/unit/test_asistente_app_adapters.py — Tests unitarios de aplicación y adaptadores."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from src.adapters.asistente.controllers.decision_agent_bot import PoliticaWhatsApp, procesar_evento
from src.adapters.asistente.controllers.estados_bot import EstadosBotMemoriaController
from src.adapters.asistente.controllers.metricas import ContadoresController
from src.adapters.asistente.gateways.chatwoot_memoria import EstadoChatwootEnMemoria
from src.adapters.asistente.gateways.faq_yaml import cargar_faq, cargar_intenciones, cargar_textos
from src.adapters.asistente.gateways.tarifas_yaml import TarifasYamlGateway
from src.application.asistente.dtos.audio import ClasificarAudioRequest
from src.application.asistente.use_cases.clasificar_audio import ClasificarAudioUseCase
from src.application.asistente.use_cases.conversar import ConversarUseCase
from src.application.asistente.use_cases.registrar_lead import (
    RegistrarLeadAsistenteInput,
    RegistrarLeadAsistenteUseCase,
)
from src.domain.asistente.entities import Conversacion
from src.domain.asistente.ports import ConversacionesRepository, ResponderAgentBotGateway
from src.domain.asistente.services.espectro import extraer_mfcc
from src.domain.asistente.services.habla import normalizar_amplitud, recortar_silencios
from src.domain.asistente.services.hmm import ClasificadorHMM, entrenar_hmm_izquierda_derecha
from src.domain.asistente.services.ngrams import ClasificadorNGrams
from src.domain.asistente.value_objects import SenalAudio
from src.domain.leads.value_objects import LeadSubmissionResult

ROOT = Path(__file__).resolve().parents[2]


class _RepoMemoria(ConversacionesRepository):
    def __init__(self) -> None:
        self.datos: dict[str, Conversacion] = {}
        self.no_entendidos: list[str] = []

    def guardar(self, id_: str, conversacion: Conversacion, momento: datetime) -> None:
        self.datos[id_] = conversacion

    def obtener(self, id_: str) -> Conversacion | None:
        return self.datos.get(id_)

    def registrar_no_entendido(self, texto: str, momento: datetime) -> None:
        self.no_entendidos.append(texto)


class _AgentBotFake(ResponderAgentBotGateway):
    def __init__(self) -> None:
        self.respuestas: list[tuple[str, str]] = []
        self.etiquetas: list[tuple[str, str]] = []

    def responder(self, conversacion_remota_id: str, contenido: str) -> str | None:
        self.respuestas.append((conversacion_remota_id, contenido))
        return f"bot-{len(self.respuestas)}"

    def etiquetar(self, conversacion_remota_id: str, etiqueta: str) -> None:
        self.etiquetas.append((conversacion_remota_id, etiqueta))

    def leer_etiquetas(self, conversacion_remota_id: str) -> frozenset[str] | None:
        return frozenset(e for r, e in self.etiquetas if r == conversacion_remota_id)


class _SubmitLeadFake:
    def __init__(self) -> None:
        self.llamadas: list[Any] = []

    async def execute(self, input_data: Any) -> LeadSubmissionResult:
        self.llamadas.append(input_data)
        return LeadSubmissionResult(status="queued", lead_id="lead-123")


def _crear_conversar() -> tuple[ConversarUseCase, _RepoMemoria, dict[str, str]]:
    repo = _RepoMemoria()
    catalogo = TarifasYamlGateway(ROOT / "data/content/planes.yaml").catalogo()
    faq = cargar_faq(ROOT / "data/asistente/faq.yaml")
    ejemplos = cargar_intenciones(ROOT / "data/asistente/intenciones.yaml")
    ngrams = ClasificadorNGrams.entrenar(ejemplos) if ejemplos else None
    textos = cargar_textos(ROOT / "data/asistente/texts.yaml")
    uc = ConversarUseCase(
        repo,
        catalogo=catalogo,
        ahora=lambda: datetime.now(UTC),
        faq=faq,
        clasificador_ngrams=ngrams,
        nuevo_id=lambda: "ses-test",
    )
    return uc, repo, textos


def test_conversar_responde_faq_y_precios_desde_yaml() -> None:
    uc, _, textos = _crear_conversar()
    t0 = uc.iniciar()
    assert t0.id == "ses-test"
    assert "bienvenida" in textos

    t1 = uc.mensaje(t0.id, "cuanto cuesta instalar powermeter o cobrar abono mensual")
    assert t1 is not None
    assert t1.respuesta.clave == "faq_precios"
    assert "A cotizar" in textos[t1.respuesta.clave]


def test_conversar_registra_no_entendido() -> None:
    uc, repo, _ = _crear_conversar()
    t0 = uc.iniciar()
    t1 = uc.mensaje(t0.id, "xyzzy blabla qwerty asdfg")
    assert t1 is not None
    assert not t1.fue_entendido
    assert len(repo.no_entendidos) == 1


def test_clasificar_audio_use_case() -> None:
    frec = 8000
    muestras = tuple(0.5 * math.sin(2.0 * math.pi * 500.0 * i / frec) for i in range(1600))
    senal = SenalAudio(muestras=muestras, frecuencia_muestreo=frec)
    tramas = extraer_mfcc(normalizar_amplitud(recortar_silencios(senal)))
    modelo = ClasificadorHMM(modelos={"powermeter": entrenar_hmm_izquierda_derecha("powermeter", [tramas, tramas])})
    uc = ClasificarAudioUseCase(modelo)
    res = uc.execute(ClasificarAudioRequest(senal=senal))
    assert res is not None
    assert res.etiqueta == "powermeter"


@pytest.mark.asyncio
async def test_registrar_lead_asistente_use_case() -> None:
    uc_conv, repo, _ = _crear_conversar()
    t0 = uc_conv.iniciar()
    uc_conv.mensaje(t0.id, "Instalación Powermeter T2 en Pilar")
    fake_submit = _SubmitLeadFake()
    uc_lead = RegistrarLeadAsistenteUseCase(
        repo,
        fake_submit,  # type: ignore[arg-type]
        ahora=lambda: datetime.now(UTC),
    )
    res = await uc_lead.execute(
        RegistrarLeadAsistenteInput(sesion_id=t0.id, nombre="Carlos", email="carlos@planta.com", empresa="Planta SA")
    )
    assert res.registrado is True
    assert res.estado == "cierre"
    assert len(fake_submit.llamadas) == 1


def test_agent_bot_responde_y_silencia_con_humano() -> None:
    uc_conv, _, textos = _crear_conversar()
    bot = _AgentBotFake()
    estados = EstadosBotMemoriaController()
    contadores = ContadoresController()
    politica = PoliticaWhatsApp(
        motivos=frozenset({"pide_persona"}),
        enlace=lambda ses, mot: f"https://wa.me/5491156297160?text={mot}",
    )

    ok = procesar_evento(
        {
            "event": "message_created",
            "message_type": "incoming",
            "content": "quiero hablar con una persona",
            "conversation": {"id": 99},
        },
        uc_conv,
        None,
        bot,
        textos,
        politica=politica,
        estados=estados,
        contadores=contadores,
    )
    assert ok is True
    assert len(bot.respuestas) == 1
    assert "wa.me" in bot.respuestas[0][1]
    assert ("99", "pide_persona") in bot.etiquetas

    # Operador humano responde -> silencia bot
    ok_humano = procesar_evento(
        {
            "event": "message_created",
            "message_type": "outgoing",
            "id": "humano-1",
            "content": "Hola, te atiende Agustín",
            "sender": {"type": "user"},
            "conversation": {"id": 99},
        },
        uc_conv,
        None,
        bot,
        textos,
        estados=estados,
        contadores=contadores,
    )
    assert ok_humano is False

    # Nuevo mensaje visitante no dispara bot porque está silenciado
    ok_despues = procesar_evento(
        {
            "event": "message_created",
            "message_type": "incoming",
            "content": "gracias",
            "conversation": {"id": 99},
        },
        uc_conv,
        None,
        bot,
        textos,
        estados=estados,
        contadores=contadores,
    )
    assert ok_despues is False
    assert EstadoChatwootEnMemoria().sesion_de("99") is None
