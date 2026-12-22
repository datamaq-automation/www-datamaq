"""src/infrastructure/fastapi/routers/asistente/api.py — Router FastAPI del asistente DataMaq."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import asyncio
import contextlib
import io
import json
import struct
import wave
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, cast

from fastapi import APIRouter, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from src.adapters.asistente.controllers.decision_agent_bot import (
    PoliticaWhatsApp,
    procesar_evento,
    renderizar_respuesta,
)
from src.adapters.asistente.controllers.estados_bot import EstadosBotMemoriaController
from src.adapters.asistente.controllers.metricas import CONTADORES_AGENT_BOT
from src.adapters.asistente.gateways.chatwoot_http import verificar_token_webhook
from src.application.asistente.dtos.audio import ClasificarAudioRequest
from src.application.asistente.dtos.conversacion import Turno
from src.application.asistente.use_cases.clasificar_audio import ClasificarAudioUseCase
from src.application.asistente.use_cases.conversar import ConversarUseCase
from src.application.asistente.use_cases.registrar_lead import (
    RegistrarLeadAsistenteInput,
    RegistrarLeadAsistenteUseCase,
)
from src.domain.asistente.ports import CanalChatwootGateway, ResponderAgentBotGateway
from src.domain.asistente.value_objects import MensajeOperador, SenalAudio
from src.infrastructure.fastapi.routers.asistente.notificador_ws import NotificadorWs

LARGO_MAXIMO_MENSAJE = 500
MAX_BYTES_WAV = 1_048_576


class MensajeIn(BaseModel):
    texto: str = Field(min_length=1, max_length=LARGO_MAXIMO_MENSAJE)


class ContactoIn(BaseModel):
    nombre: str = Field(min_length=1, max_length=120)
    email: str | None = Field(default=None, max_length=180)
    celular: str | None = Field(default=None, max_length=60)
    empresa: str | None = Field(default=None, max_length=160)
    pagina: str | None = Field(default=None, max_length=300)


@dataclass(frozen=True, slots=True)
class ConfigRouterAsistente:
    """Dependencias inyectadas desde la capa de composición para el router del asistente."""

    conversar: ConversarUseCase
    textos: Mapping[str, str]
    registrar_lead: RegistrarLeadAsistenteUseCase | None = None
    clasificar_audio: ClasificarAudioUseCase | None = None
    umbral_audio: float = 0.65
    chatwoot: CanalChatwootGateway | None = None
    agente_bot: ResponderAgentBotGateway | None = None
    secreto_webhook: str = ""
    secreto_agent_bot: str = ""
    politica: PoliticaWhatsApp | None = None


def _decodificar_wav_bytes(crudo: bytes) -> SenalAudio:
    with wave.open(io.BytesIO(crudo), "rb") as wav:
        canales = wav.getnchannels()
        ancho = wav.getsampwidth()
        frecuencia = wav.getframerate()
        n_frames = wav.getnframes()
        if ancho != 2 or n_frames <= 0 or frecuencia <= 0:
            raise ValueError("Formato WAV no soportado (se requiere PCM 16-bit).")
        frames = wav.readframes(n_frames)
    total_muestras = len(frames) // 2
    enteros = struct.unpack(f"<{total_muestras}h", frames)
    if canales > 1:
        mono = tuple(sum(enteros[i : i + canales]) / (canales * 32768.0) for i in range(0, len(enteros), canales))
    else:
        mono = tuple(v / 32768.0 for v in enteros)
    return SenalAudio(muestras=mono, frecuencia_muestreo=frecuencia)


def _turno_a_json(
    turno: Turno, textos: Mapping[str, str], *, extra: Mapping[str, object] | None = None
) -> JSONResponse:
    cuerpo: dict[str, object] = {
        "id": turno.id,
        "estado": turno.estado,
        "mensaje": renderizar_respuesta(turno.respuesta, textos),
        "clave": turno.respuesta.clave,
        "opciones": [{"clave": op.clave, "etiqueta": op.etiqueta} for op in turno.respuesta.opciones],
        "slots": {
            "servicio": turno.slots.servicio,
            "tarifa": turno.slots.tarifa,
            "zona": turno.slots.zona,
            "contacto": turno.slots.contacto,
        },
        "motivo_derivacion": turno.motivo_derivacion,
        "fue_entendido": turno.fue_entendido,
    }
    if extra:
        cuerpo.update(extra)
    return JSONResponse(status_code=200, content=cuerpo)


async def _leer_wav_request(request: Request) -> bytes:
    ctype = (request.headers.get("content-type") or "").lower()
    if "multipart/form-data" in ctype:
        form = await request.form()
        archivo = form.get("audio")
        if archivo is None or not hasattr(archivo, "read"):
            return b""
        leido = await archivo.read()  # type: ignore[union-attr]
        return bytes(leido) if isinstance(leido, (bytes, bytearray)) else b""
    return await request.body()


def _respuesta_audio_no_entendido(id_: str, cfg: ConfigRouterAsistente) -> JSONResponse:
    return JSONResponse(
        status_code=200,
        content={
            "id": id_,
            "estado": cfg.conversar.estado_actual(id_),
            "mensaje": cfg.textos.get(
                "audio_no_entendido", "No pude distinguir el audio. ¿Podés escribir tu consulta?"
            ),
            "clave": "audio_no_entendido",
            "opciones": [],
            "fue_entendido": False,
        },
    )


def _procesar_senal_audio(id_: str, senal: SenalAudio, cfg: ConfigRouterAsistente) -> JSONResponse:
    if cfg.clasificar_audio is None:
        return _respuesta_audio_no_entendido(id_, cfg)
    pred = cfg.clasificar_audio.execute(ClasificarAudioRequest(senal=senal))
    if pred is not None and pred.confianza >= cfg.umbral_audio:
        turno = cfg.conversar.mensaje(id_, pred.etiqueta)
        if turno is not None:
            return _turno_a_json(
                turno,
                cfg.textos,
                extra={"audio": {"etiqueta": pred.etiqueta, "confianza": round(pred.confianza, 3)}},
            )
    return _respuesta_audio_no_entendido(id_, cfg)


def _registrar_rutas_conversacion(router: APIRouter, cfg: ConfigRouterAsistente) -> None:
    @router.post("/conversaciones", status_code=201)
    async def iniciar_conversacion() -> JSONResponse:
        turno = cfg.conversar.iniciar()
        CONTADORES_AGENT_BOT.inc("conversaciones_iniciadas")
        if cfg.chatwoot is not None:
            cfg.chatwoot.iniciar_conversacion(turno.id)
        resp = _turno_a_json(turno, cfg.textos)
        resp.status_code = 201
        return resp

    @router.post("/conversaciones/{id_}/mensajes")
    async def enviar_mensaje(id_: str, cuerpo: MensajeIn) -> JSONResponse:
        texto = cuerpo.texto.strip()
        if not texto:
            return JSONResponse(status_code=422, content={"detail": "El mensaje no puede estar vacío."})
        turno = cfg.conversar.mensaje(id_, texto)
        if turno is None:
            return JSONResponse(status_code=404, content={"detail": "Conversación no encontrada."})
        CONTADORES_AGENT_BOT.inc("mensajes_texto")
        if cfg.chatwoot is not None:
            cfg.chatwoot.enviar_mensaje(id_, texto, tipo="incoming")
        return _turno_a_json(turno, cfg.textos)


def _registrar_rutas_audio_y_contacto(router: APIRouter, cfg: ConfigRouterAsistente) -> None:
    @router.post("/conversaciones/{id_}/audio")
    async def enviar_audio(id_: str, request: Request) -> JSONResponse:
        if cfg.conversar.estado_actual(id_) is None:
            return JSONResponse(status_code=404, content={"detail": "Conversación no encontrada."})
        crudo = await _leer_wav_request(request)
        if not crudo or len(crudo) > MAX_BYTES_WAV:
            return JSONResponse(status_code=400, content={"detail": "Audio WAV inválido o mayor a 1 MB."})
        try:
            senal = _decodificar_wav_bytes(crudo)
        except Exception:
            return JSONResponse(
                status_code=400, content={"detail": "No se pudo decodificar el archivo WAV PCM 16-bit."}
            )
        CONTADORES_AGENT_BOT.inc("mensajes_audio")
        if cfg.chatwoot is not None:
            cfg.chatwoot.enviar_audio(id_, crudo, nombre="consulta.wav")
        return _procesar_senal_audio(id_, senal, cfg)

    @router.post("/conversaciones/{id_}/contacto")
    async def enviar_contacto(id_: str, cuerpo: ContactoIn) -> JSONResponse:
        if cfg.registrar_lead is None:
            return JSONResponse(status_code=503, content={"detail": "Registro de contacto no disponible."})
        if cfg.conversar.estado_actual(id_) is None:
            return JSONResponse(status_code=404, content={"detail": "Conversación no encontrada."})
        res = await cfg.registrar_lead.execute(
            RegistrarLeadAsistenteInput(
                sesion_id=id_,
                nombre=cuerpo.nombre,
                email=cuerpo.email,
                celular=cuerpo.celular,
                empresa=cuerpo.empresa,
                pagina=cuerpo.pagina,
            )
        )
        return JSONResponse(
            status_code=200,
            content={
                "registrado": res.registrado,
                "estado": res.estado,
                "mensaje": cfg.textos.get("cierre_derivacion", res.mensaje),
            },
        )


def _registrar_rutas_tiempo_real(router: APIRouter, cfg: ConfigRouterAsistente, notificador: NotificadorWs) -> None:
    @router.get("/conversaciones/{id_}/mensajes")
    async def obtener_mensajes_operador(id_: str, cursor: int = Query(default=0, ge=0)) -> JSONResponse:
        if cfg.chatwoot is None:
            return JSONResponse(status_code=200, content={"mensajes": [], "cursor": cursor})
        mensajes, nuevo_cursor = cfg.chatwoot.mensajes_operador(id_, desde=cursor)
        return JSONResponse(
            status_code=200,
            content={
                "mensajes": [{"id": m.id_remoto, "contenido": m.contenido, "creado_en": m.creado_en} for m in mensajes],
                "cursor": nuevo_cursor,
            },
        )

    @router.websocket("/conversaciones/{id_}/ws")
    async def websocket_conversacion(websocket: WebSocket, id_: str) -> None:
        await websocket.accept()
        cola = notificador.suscribir(id_)
        try:
            if cfg.chatwoot is not None:
                pendientes, _ = cfg.chatwoot.mensajes_operador(id_, desde=0)
                for m in pendientes:
                    await websocket.send_json({"tipo": "operador", "contenido": m.contenido, "id": m.id_remoto})
            while True:
                try:
                    await websocket.send_json(await asyncio.wait_for(cola.get(), timeout=15.0))
                except TimeoutError:
                    await websocket.send_json({"tipo": "ping"})
        except WebSocketDisconnect:
            pass
        finally:
            with contextlib.suppress(Exception):
                notificador.desuscribir(id_, cola)


def _registrar_rutas_widget(router: APIRouter, cfg: ConfigRouterAsistente, notificador: NotificadorWs) -> None:
    _registrar_rutas_conversacion(router, cfg)
    _registrar_rutas_audio_y_contacto(router, cfg)
    _registrar_rutas_tiempo_real(router, cfg, notificador)


def _datos_operador(evento: dict[str, Any]) -> tuple[str, str, str] | None:
    if evento.get("event") != "message_created" or evento.get("message_type") != "outgoing" or evento.get("private"):
        return None
    conv = evento.get("conversation")
    if not isinstance(conv, dict):
        return None
    remota_id = str(cast(dict[str, Any], conv).get("id", ""))
    contenido = str(evento.get("content", "")).strip()
    if not remota_id or not contenido:
        return None
    return (remota_id, contenido, str(evento.get("id", "")) or contenido[:24])


def _manejar_webhook_operador(evento: dict[str, Any], cfg: ConfigRouterAsistente, notificador: NotificadorWs) -> None:
    if cfg.chatwoot is None:
        return
    datos = _datos_operador(evento)
    if datos is None:
        return
    remota_id, contenido, msg_id = datos
    sesion_id = cfg.chatwoot.estado.sesion_de(remota_id)
    if sesion_id and cfg.chatwoot.estado.encolar(sesion_id, MensajeOperador(id_remoto=msg_id, contenido=contenido)):
        notificador.notificar(sesion_id, {"tipo": "operador", "contenido": contenido})


def _registrar_rutas_chatwoot(
    router: APIRouter,
    cfg: ConfigRouterAsistente,
    notificador: NotificadorWs,
    estados_bot: EstadosBotMemoriaController,
) -> None:
    @router.post("/agent-bot")
    async def agent_bot_webhook(request: Request) -> JSONResponse:
        if cfg.secreto_agent_bot and not verificar_token_webhook(
            cfg.secreto_agent_bot, request.headers.get("x-chatwoot-token", "")
        ):
            return JSONResponse(status_code=403, content={"detail": "Token inválido."})
        if cfg.agente_bot is None:
            return JSONResponse(status_code=503, content={"detail": "Agent Bot de Chatwoot no configurado."})
        try:
            evento_raw: Any = json.loads((await request.body()).decode("utf-8"))
        except Exception:
            return JSONResponse(status_code=400, content={"detail": "JSON inválido."})
        if not isinstance(evento_raw, dict):
            return JSONResponse(status_code=400, content={"detail": "Payload inválido."})
        respondio = procesar_evento(
            cast(dict[str, Any], evento_raw),
            cfg.conversar,
            cfg.chatwoot,
            cfg.agente_bot,
            cfg.textos,
            notificador=notificador,
            politica=cfg.politica,
            estados=estados_bot,
        )
        return JSONResponse(status_code=200, content={"ok": True, "respondio": respondio})

    @router.post("/webhook/chatwoot/{token}")
    async def webhook_chatwoot_operador(token: str, request: Request) -> JSONResponse:
        if cfg.secreto_webhook and not verificar_token_webhook(cfg.secreto_webhook, token):
            return JSONResponse(status_code=403, content={"detail": "Token inválido."})
        try:
            evento_raw: Any = json.loads((await request.body()).decode("utf-8"))
        except Exception:
            return JSONResponse(status_code=400, content={"detail": "JSON inválido."})
        if isinstance(evento_raw, dict):
            _manejar_webhook_operador(cast(dict[str, Any], evento_raw), cfg, notificador)
        return JSONResponse(status_code=200, content={"ok": True})

    @router.get("/metricas")
    async def metricas_asistente() -> JSONResponse:
        return JSONResponse(status_code=200, content=CONTADORES_AGENT_BOT.snapshot())


def crear_router_asistente(cfg: ConfigRouterAsistente) -> APIRouter:
    """Construye el APIRouter completo del asistente web + audio + Chatwoot."""
    router = APIRouter(prefix="/api/asistente", tags=["asistente"])
    notificador = NotificadorWs()
    estados_bot = EstadosBotMemoriaController()
    _registrar_rutas_widget(router, cfg, notificador)
    _registrar_rutas_chatwoot(router, cfg, notificador, estados_bot)
    return router
