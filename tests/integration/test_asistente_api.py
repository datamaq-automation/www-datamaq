"""tests/integration/test_asistente_api.py — Tests de integración para SQLite y API FastAPI."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import io
import math
import struct
import wave
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.adapters.asistente.controllers.decision_agent_bot import PoliticaWhatsApp
from src.adapters.asistente.gateways.chatwoot_memoria import EstadoChatwootEnMemoria
from src.adapters.asistente.gateways.faq_yaml import cargar_faq, cargar_textos
from src.adapters.asistente.gateways.tarifas_yaml import TarifasYamlGateway
from src.application.asistente.use_cases.clasificar_audio import ClasificarAudioUseCase
from src.application.asistente.use_cases.conversar import ConversarUseCase
from src.application.asistente.use_cases.registrar_lead import RegistrarLeadAsistenteUseCase
from src.domain.asistente.ports import CanalChatwootGateway, ResponderAgentBotGateway
from src.domain.asistente.services.espectro import extraer_mfcc
from src.domain.asistente.services.habla import normalizar_amplitud, recortar_silencios
from src.domain.asistente.services.hmm import ClasificadorHMM, entrenar_hmm_izquierda_derecha
from src.domain.asistente.value_objects import MensajeOperador, SenalAudio
from src.domain.leads.value_objects import LeadSubmissionResult
from src.infrastructure.fastapi.routers.asistente.api import ConfigRouterAsistente, crear_router_asistente
from src.infrastructure.persistence.repositories.asistente_repository import (
    SqliteConversacionesRepository,
    SqliteEstadoChatwootRepository,
)

ROOT = Path(__file__).resolve().parents[2]


def _generar_wav_bytes(freq: float = 440.0, duracion_muestras: int = 1600, tasa: int = 8000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(tasa)
        muestras = [int(16000 * math.sin(2.0 * math.pi * freq * i / tasa)) for i in range(duracion_muestras)]
        wav.writeframes(struct.pack(f"<{len(muestras)}h", *muestras))
    return buf.getvalue()


class _AgentBotStub(ResponderAgentBotGateway):
    def __init__(self) -> None:
        self.respuestas: list[tuple[str, str]] = []
        self.etiquetas: list[tuple[str, str]] = []

    def responder(self, conversacion_remota_id: str, contenido: str) -> str | None:
        self.respuestas.append((conversacion_remota_id, contenido))
        return "msg-1"

    def etiquetar(self, conversacion_remota_id: str, etiqueta: str) -> None:
        self.etiquetas.append((conversacion_remota_id, etiqueta))

    def leer_etiquetas(self, conversacion_remota_id: str) -> frozenset[str] | None:
        return frozenset()


class _CanalStub(CanalChatwootGateway):
    def __init__(self, estado: EstadoChatwootEnMemoria) -> None:
        self._estado = estado
        self.audios: list[bytes] = []

    @property
    def estado(self) -> EstadoChatwootEnMemoria:
        return self._estado

    def iniciar_conversacion(self, sesion_id: str) -> str | None:
        self._estado.vincular(sesion_id, f"rem-{sesion_id}", f"src-{sesion_id}")
        return f"rem-{sesion_id}"

    def enviar_mensaje(self, sesion_id: str, contenido: str, *, tipo: str = "incoming") -> None:
        pass

    def enviar_audio(self, sesion_id: str, audio_wav: bytes, nombre: str = "consulta.wav") -> None:
        self.audios.append(audio_wav)

    def actualizar_contacto(
        self, sesion_id: str, *, nombre: str, email: str, celular: str, atributos: Any = None
    ) -> None:
        pass

    def mensajes_operador(self, sesion_id: str, *, desde: int = 0) -> tuple[list[MensajeOperador], int]:
        return self._estado.entrantes(sesion_id, desde)


class _SubmitLeadStub:
    async def execute(self, input_data: Any) -> LeadSubmissionResult:
        return LeadSubmissionResult(status="queued", lead_id="lead-99")


def _crear_app_prueba(tmp_path: Path) -> tuple[Any, _AgentBotStub, _CanalStub]:
    db_path = tmp_path / "asistente_test.db"
    repo = SqliteConversacionesRepository(db_path)
    catalogo = TarifasYamlGateway(ROOT / "data/content/planes.yaml").catalogo()
    faq = cargar_faq(ROOT / "data/asistente/faq.yaml")
    textos = cargar_textos(ROOT / "data/asistente/texts.yaml")

    conversar = ConversarUseCase(repo, catalogo=catalogo, ahora=lambda: datetime.now(UTC), faq=faq)
    registrar_lead = RegistrarLeadAsistenteUseCase(
        repo,
        _SubmitLeadStub(),  # type: ignore[arg-type]
        ahora=lambda: datetime.now(UTC),
    )

    frec = 8000
    muestras = tuple(0.5 * math.sin(2.0 * math.pi * 440.0 * i / frec) for i in range(1600))
    tramas = extraer_mfcc(
        normalizar_amplitud(recortar_silencios(SenalAudio(muestras=muestras, frecuencia_muestreo=frec)))
    )
    modelo_audio = ClasificadorHMM(
        modelos={"powermeter": entrenar_hmm_izquierda_derecha("powermeter", [tramas, tramas])}
    )

    estado_cw = EstadoChatwootEnMemoria()
    canal = _CanalStub(estado_cw)
    agente = _AgentBotStub()

    router = crear_router_asistente(
        ConfigRouterAsistente(
            conversar=conversar,
            textos=textos,
            registrar_lead=registrar_lead,
            clasificar_audio=ClasificarAudioUseCase(modelo_audio),
            umbral_audio=0.5,
            chatwoot=canal,
            agente_bot=agente,
            secreto_webhook="sec-wh",
            secreto_agent_bot="sec-ab",
            politica=PoliticaWhatsApp(
                motivos=frozenset({"pide_persona"}), enlace=lambda s, m: f"https://wa.me/1?s={s}"
            ),
        )
    )
    app = FastAPI()
    app.include_router(router)
    return TestClient(app), agente, canal


def test_sqlite_repositorios_roundtrip(tmp_path: Path) -> None:
    db = tmp_path / "repo.db"
    estado_cw = SqliteEstadoChatwootRepository(db)
    estado_cw.vincular("s1", "r1", "src1")
    assert estado_cw.remota_de("s1") == "r1"
    assert estado_cw.sesion_de("r1") == "s1"
    assert estado_cw.source_de("s1") == "src1"
    assert estado_cw.encolar("s1", MensajeOperador(id_remoto="m1", contenido="Hola")) is True
    assert estado_cw.encolar("s1", MensajeOperador(id_remoto="m1", contenido="Hola")) is False
    msgs, cursor = estado_cw.entrantes("s1", 0)
    assert len(msgs) == 1 and cursor == 1


def test_flujo_completo_api_texto_audio_contacto_y_chatwoot(tmp_path: Path) -> None:
    client, agente, canal = _crear_app_prueba(tmp_path)

    r_ini = client.post("/api/asistente/conversaciones")
    assert r_ini.status_code == 201
    ses_id: str = str(r_ini.json()["id"])

    r_msg = client.post(f"/api/asistente/conversaciones/{ses_id}/mensajes", json={"texto": "tengo multas de coseno fi"})
    assert r_msg.status_code == 200
    assert r_msg.json()["clave"] == "faq_factor_potencia"

    wav_bytes = _generar_wav_bytes()
    r_aud = client.post(
        f"/api/asistente/conversaciones/{ses_id}/audio",
        content=wav_bytes,
        headers={"Content-Type": "audio/wav"},
    )
    assert r_aud.status_code == 200
    assert r_aud.json()["audio"]["etiqueta"] == "powermeter"
    assert len(canal.audios) == 1

    r_aud_bad = client.post(f"/api/asistente/conversaciones/{ses_id}/audio", content=b"no-wav")
    assert r_aud_bad.status_code == 400

    r_cnt = client.post(
        f"/api/asistente/conversaciones/{ses_id}/contacto",
        json={"nombre": "Agustín", "email": "a@planta.com"},
    )
    assert r_cnt.status_code == 200
    assert r_cnt.json()["registrado"] is True

    # Agent Bot
    r_ab_403 = client.post("/api/asistente/agent-bot", json={"event": "message_created"})
    assert r_ab_403.status_code == 403

    r_ab_ok = client.post(
        "/api/asistente/agent-bot",
        headers={"x-chatwoot-token": "sec-ab"},
        json={
            "event": "message_created",
            "message_type": "incoming",
            "content": "quiero hablar con un asesor",
            "conversation": {"id": 555},
        },
    )
    assert r_ab_ok.status_code == 200
    assert r_ab_ok.json()["respondio"] is True
    assert len(agente.respuestas) == 1

    # Webhook operador humano -> widget polling
    r_wh = client.post(
        "/api/asistente/webhook/chatwoot/sec-wh",
        json={
            "event": "message_created",
            "message_type": "outgoing",
            "id": "op-1",
            "content": "Hola, soy Agustín",
            "conversation": {"id": f"rem-{ses_id}"},
        },
    )
    assert r_wh.status_code == 200
    r_poll = client.get(f"/api/asistente/conversaciones/{ses_id}/mensajes?cursor=0")
    assert r_poll.status_code == 200
    assert r_poll.json()["mensajes"][0]["contenido"] == "Hola, soy Agustín"

    r_met = client.get("/api/asistente/metricas")
    assert r_met.status_code == 200
