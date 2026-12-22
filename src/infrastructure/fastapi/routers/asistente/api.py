"""Router FastAPI del asistente conversacional DataMaq (widget web + audio + Chatwoot)."""

from __future__ import annotations

import asyncio
import contextlib
import io
import json
import struct
import wave
from collections.abc import Mapping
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
from src.domain.asistente.services.hmm import ClasificadorHMM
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
        mono = tuple(
            sum(enteros[i : i + canales]) / (canales * 32768.0)
            for i in range(0, len(enteros), canales)
        )
    else:
        mono = tuple(v / 32768.0 for v in enteros)
    return SenalAudio(muestras=mono, frecuencia_muestreo=frecuencia)


def _turno_a_json(turno: Turno, textos: Mapping[str, str], *, extra: Mapping[str, object] | None = None) -> JSONResponse:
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


def crear_router_asistente(
    conversar: ConversarUseCase,
    textos: Mapping[str, str],
    *,
    registrar_lead: RegistrarLeadAsistenteUseCase | None = None,
    modelo_audio: ClasificadorHMM | None = None,
    umbral_audio: float = 0.65,
    chatwoot: CanalChatwootGateway | None = None,
    agente_bot: ResponderAgentBotGateway | None = None,
    secreto_webhook: str = "",
    secreto_agent_bot: str = "",
    politica: PoliticaWhatsApp | None = None,
) -> APIRouter:
    """Construye el APIRouter completo del asistente web + audio + Chatwoot."""
    router = APIRouter(prefix="/api/asistente", tags=["asistente"])
    notificador = NotificadorWs()
    estados_bot = EstadosBotMemoriaController()

    @router.post("/conversaciones", status_code=201)
    async def iniciar_conversacion() -> JSONResponse:
        turno = conversar.iniciar()
        CONTADORES_AGENT_BOT.inc("conversaciones_iniciadas")
        if chatwoot is not None:
            chatwoot.iniciar_conversacion(turno.id)
        resp = _turno_a_json(turno, textos)
        resp.status_code = 201
        return resp

    @router.post("/conversaciones/{id_}/mensajes")
    async def enviar_mensaje(id_: str, cuerpo: MensajeIn) -> JSONResponse:
        texto = cuerpo.texto.strip()
        if not texto:
            return JSONResponse(status_code=422, content={"detail": "El mensaje no puede estar vacío."})
        turno = conversar.mensaje(id_, texto)
        if turno is None:
            return JSONResponse(status_code=404, content={"detail": "Conversación no encontrada."})
        CONTADORES_AGENT_BOT.inc("mensajes_texto")
        if chatwoot is not None:
            chatwoot.enviar_mensaje(id_, texto, tipo="incoming")
        return _turno_a_json(turno, textos)

    @router.post("/conversaciones/{id_}/audio")
    async def enviar_audio(id_: str, request: Request) -> JSONResponse:
        if conversar.estado_actual(id_) is None:
            return JSONResponse(status_code=404, content={"detail": "Conversación no encontrada."})
        crudo = await _leer_wav_request(request)
        if not crudo or len(crudo) > MAX_BYTES_WAV:
            return JSONResponse(status_code=400, content={"detail": "Audio WAV inválido o mayor a 1 MB."})
        try:
            senal = _decodificar_wav_bytes(crudo)
        except Exception:
            return JSONResponse(status_code=400, content={"detail": "No se pudo decodificar el archivo WAV PCM 16-bit."})

        CONTADORES_AGENT_BOT.inc("mensajes_audio")
        if chatwoot is not None:
            chatwoot.enviar_audio(id_, crudo, nombre="consulta.wav")

        if modelo_audio is not None and modelo_audio.modelos:
            clasificar_uc = ClasificarAudioUseCase(modelo_audio)
            pred = clasificar_uc.execute(ClasificarAudioRequest(senal=senal))
            if pred is not None and pred.confianza >= umbral_audio:
                turno = conversar.mensaje(id_, pred.etiqueta)
                if turno is not None:
                    return _turno_a_json(
                        turno,
                        textos,
                        extra={"audio": {"etiqueta": pred.etiqueta, "confianza": round(pred.confianza, 3)}},
                    )

        return JSONResponse(
            status_code=200,
            content={
                "id": id_,
                "estado": conversar.estado_actual(id_),
                "mensaje": textos.get("audio_no_entendido", "No pude distinguir el audio. ¿Podés escribir tu consulta?"),
                "clave": "audio_no_entendido",
                "opciones": [],
                "fue_entendido": False,
            },
        )

    @router.post("/conversaciones/{id_}/contacto")
    async def enviar_contacto(id_: str, cuerpo: ContactoIn) -> JSONResponse:
        if registrar_lead is None:
            return JSONResponse(status_code=503, content={"detail": "Registro de contacto no disponible."})
        if conversar.estado_actual(id_) is None:
            return JSONResponse(status_code=404, content={"detail": "Conversación no encontrada."})
        res = await registrar_lead.execute(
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
                "mensaje": textos.get("cierre_derivacion", res.mensaje),
            },
        )

    @router.get("/conversaciones/{id_}/mensajes")
    async def obtener_mensajes_operador(id_: str, cursor: int = Query(default=0, ge=0)) -> JSONResponse:
        if chatwoot is None:
            return JSONResponse(status_code=200, content={"mensajes": [], "cursor": cursor})
        mensajes, nuevo_cursor = chatwoot.mensajes_operador(id_, desde=cursor)
        return JSONResponse(
            status_code=200,
            content={
                "mensajes": [
                    {"id": m.id_remoto, "contenido": m.contenido, "creado_en": m.creado_en}
                    for m in mensajes
                ],
                "cursor": nuevo_cursor,
            },
        )

    @router.websocket("/conversaciones/{id_}/ws")
    async def websocket_conversacion(websocket: WebSocket, id_: str) -> None:
        await websocket.accept()
        cola = notificador.suscribir(id_)
        cursor = 0
        try:
            if chatwoot is not None:
                pendientes, cursor = chatwoot.mensajes_operador(id_, desde=0)
                for m in pendientes:
                    await websocket.send_json({"tipo": "operador", "contenido": m.contenido, "id": m.id_remoto})
            while True:
                try:
                    payload = await asyncio.wait_for(cola.get(), timeout=15.0)
                    await websocket.send_json(payload)
                except TimeoutError:
                    await websocket.send_json({"tipo": "ping"})
        except WebSocketDisconnect:
            pass
        finally:
            with contextlib.suppress(Exception):
                notificador.desuscribir(id_, cola)

    @router.post("/agent-bot")
    async def agent_bot_webhook(request: Request) -> JSONResponse:
        if secreto_agent_bot:
            token_hdr = request.headers.get("x-chatwoot-token", "")
            if not verificar_token_webhook(secreto_agent_bot, token_hdr):
                return JSONResponse(status_code=403, content={"detail": "Token inválido."})
        if agente_bot is None:
            return JSONResponse(status_code=503, content={"detail": "Agent Bot de Chatwoot no configurado."})
        cuerpo = await request.body()
        try:
            evento_raw: Any = json.loads(cuerpo.decode("utf-8"))
        except Exception:
            return JSONResponse(status_code=400, content={"detail": "JSON inválido."})
        if not isinstance(evento_raw, dict):
            return JSONResponse(status_code=400, content={"detail": "Payload inválido."})
        respondio = procesar_evento(
            cast(dict[str, Any], evento_raw),
            conversar,
            chatwoot,
            agente_bot,
            textos,
            notificador=notificador,
            politica=politica,
            estados=estados_bot,
        )
        return JSONResponse(status_code=200, content={"ok": True, "respondio": respondio})

    @router.post("/webhook/chatwoot/{token}")
    async def webhook_chatwoot_operador(token: str, request: Request) -> JSONResponse:
        if secreto_webhook and not verificar_token_webhook(secreto_webhook, token):
            return JSONResponse(status_code=403, content={"detail": "Token inválido."})
        cuerpo = await request.body()
        try:
            evento_raw: Any = json.loads(cuerpo.decode("utf-8"))
        except Exception:
            return JSONResponse(status_code=400, content={"detail": "JSON inválido."})
        if not isinstance(evento_raw, dict):
            return JSONResponse(status_code=200, content={"ok": True})
        evento = cast(dict[str, Any], evento_raw)
        if evento.get("event") == "message_created" and evento.get("message_type") == "outgoing" and not evento.get("private"):
            conv = evento.get("conversation")
            remota_id = str(cast(dict[str, Any], conv).get("id", "")) if isinstance(conv, dict) else ""
            contenido = str(evento.get("content", "")).strip()
            msg_id = str(evento.get("id", ""))
            if chatwoot is not None and remota_id and contenido:
                sesion_id = chatwoot.estado.sesion_de(remota_id)
                if sesion_id:
                    nuevo = chatwoot.estado.encolar(
                        sesion_id,
                        MensajeOperador(id_remoto=msg_id or contenido[:24], contenido=contenido),
                    )
                    if nuevo:
                        notificador.notificar(sesion_id, {"tipo": "operador", "contenido": contenido})
        return JSONResponse(status_code=200, content={"ok": True})

    @router.get("/metricas")
    async def metricas_asistente() -> JSONResponse:
        return JSONResponse(status_code=200, content=CONTADORES_AGENT_BOT.snapshot())

    return router
