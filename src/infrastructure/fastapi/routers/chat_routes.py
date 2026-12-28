"""src/infrastructure/fastapi/routers/chat_routes.py — API del panel de chat del sitio."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from typing import Annotated, Any
from urllib.parse import unquote

from fastapi import APIRouter, Cookie, Depends, Header, HTTPException, Query, Request
from fastapi.responses import JSONResponse

from src.adapters.chat.controllers.chat_web_controller import (
    FALLAS_DEL_CRM,
    TAMANO_MAXIMO,
    ChatWebController,
    DemasiadasConversacionesError,
    Envio,
    EnvioFallidoError,
    archivo_admitido,
    escribir_sesion,
    leer_sesion,
    nombre_limpio,
)
from src.application.chat.dtos.chat_web_dto import MensajeWebDTO, OrigenChatDTO
from src.domain.chat.entities import ArchivoRecibido, SesionChat
from src.infrastructure.composicion.chat import crear_chat_web
from src.infrastructure.fastapi.middleware import devolver_cupo, excede_limite, get_client_ip
from src.infrastructure.settings.config import config

# Mismo nombre y duración que declara /privacidad (sección 7).
COOKIE = "cw_conversation"
DURACION_COOKIE_S = 365 * 24 * 3600
ENVIOS_POR_MINUTO = 20
LECTURAS_POR_MINUTO = 60
CONVERSACIONES_POR_HORA = 5
REGISTROS_SIN_CRM_POR_HORA = 5

router = APIRouter(prefix="/api/chat", tags=["chat"])

Controlador = Annotated[ChatWebController | None, Depends(crear_chat_web)]
Sesion = Annotated[str | None, Cookie(alias=COOKIE)]


def _exigir(controlador: ChatWebController | None) -> ChatWebController:
    if controlador is None:
        raise HTTPException(status_code=404, detail="No encontrado")
    return controlador


def _limitar(request: Request, operacion: str, maximo: int) -> None:
    if excede_limite(f"chat:{operacion}:{get_client_ip(request)}", maximo, 60):
        raise HTTPException(status_code=429, detail="Demasiados mensajes seguidos. Probá en un minuto.")


class _Cupo:
    """Tope por hora y por IP. Lo que no se pudo hacer no gasta: si no, cinco reintentos con el CRM caído lo agotan."""

    def __init__(self, request: Request, operacion: str, maximo: int) -> None:
        self._clave = f"chat:{operacion}:{get_client_ip(request)}"
        self._maximo = maximo
        self._tomado = False

    def tomar(self) -> bool:
        self._tomado = not excede_limite(self._clave, self._maximo, 3600)
        return self._tomado

    def devolver(self) -> None:
        if self._tomado:
            devolver_cupo(self._clave)


def _recordar(respuesta: JSONResponse, sesion: SesionChat) -> JSONResponse:
    respuesta.set_cookie(
        COOKIE,
        escribir_sesion(sesion),
        max_age=DURACION_COOKIE_S,
        httponly=True,
        samesite="lax",
        secure=config.BASE_URL.startswith("https://"),
    )
    return respuesta


def _responder(envio: Envio) -> JSONResponse:
    return _recordar(JSONResponse({"conversacion": envio.sesion.conversacion, "mensaje": envio.mensaje}), envio.sesion)


def _tras_la_falla(respuesta: JSONResponse, falla: EnvioFallidoError, cupo: _Cupo) -> JSONResponse:
    """Si la conversación llegó a crearse, el reintento la usa; si es seguro que no, no gastó cupo."""
    if falla.sin_crear:
        cupo.devolver()
    return respuesta if falla.sesion is None else _recordar(respuesta, falla.sesion)


async def _registrar_sin_crm(request: Request, chat: ChatWebController, cuerpo: MensajeWebDTO) -> JSONResponse | None:
    """None si no hay contacto o la consulta no quedó en ningún lado."""
    cupo = _Cupo(request, "sin-crm", REGISTROS_SIN_CRM_POR_HORA)
    contacto = await chat.registrar_sin_crm(
        [*cuerpo.pendientes, cuerpo.texto], cuerpo.origen.atributos(), cupo.tomar, cuerpo.contacto
    )
    if not contacto:
        cupo.devolver()
        return None
    return JSONResponse({"conversacion": None, "mensaje": None, "registrada": True, "contacto": contacto})


def _sin_servicio() -> JSONResponse:
    # JSON y no HTTPException: el manejador de errores 5xx devuelve la página HTML.
    return JSONResponse({"detail": "El chat no responde."}, status_code=502)


@router.get("/mensajes")
async def leer_mensajes(
    request: Request, controlador: Controlador, cookie: Sesion = None, *, completo: bool = False
) -> Any:
    """`completo` trae también lo anterior a los últimos 20: se pide una vez, al abrir el panel."""
    chat = _exigir(controlador)
    _limitar(request, "leer", LECTURAS_POR_MINUTO)
    sesion = leer_sesion(cookie)
    try:
        mensajes = await chat.mensajes(sesion, completo=completo)
    except FALLAS_DEL_CRM:
        return _sin_servicio()
    return JSONResponse(
        {"conversacion": sesion.conversacion if sesion else None, "mensajes": mensajes},
        headers={"Cache-Control": "no-store"},
    )


@router.post("/mensajes")
async def enviar_mensaje(
    request: Request, cuerpo: MensajeWebDTO, controlador: Controlador, cookie: Sesion = None
) -> Any:
    """Si el CRM no responde y la persona dejó un contacto, contesta `registrada` y la consulta queda en la base."""
    chat = _exigir(controlador)
    _limitar(request, "enviar", ENVIOS_POR_MINUTO)
    cupo = _Cupo(request, "nueva", CONVERSACIONES_POR_HORA)
    try:
        envio = await chat.enviar_texto(leer_sesion(cookie), cuerpo.texto, cuerpo.origen.atributos(), cupo.tomar)
    except DemasiadasConversacionesError:
        # El tope puede haberse gastado en reintentos con el CRM colgado: un contacto no se pierde por eso.
        registrada = await _registrar_sin_crm(request, chat, cuerpo)
        if registrada is None:
            raise HTTPException(status_code=429, detail="Demasiadas conversaciones nuevas.") from None
        return registrada
    except EnvioFallidoError as falla:
        registrada = await _registrar_sin_crm(request, chat, cuerpo)
        return _tras_la_falla(registrada or _sin_servicio(), falla, cupo)
    return _responder(envio)


async def _leer_cuerpo(request: Request) -> bytes:
    """Corta apenas se pasa del máximo, sin confiar en Content-Length."""
    contenido = bytearray()
    async for parte in request.stream():
        contenido += parte
        if len(contenido) > TAMANO_MAXIMO:
            raise HTTPException(status_code=413, detail="El archivo pesa más de 10 MB.")
    return bytes(contenido)


@router.post("/archivos")
async def enviar_archivo(
    request: Request,
    controlador: Controlador,
    nombre: Annotated[str, Header(alias="X-Nombre-Archivo", max_length=600)] = "",
    pagina_origen: Annotated[str, Query(max_length=300)] = "",
    cookie: Sesion = None,
) -> Any:
    """El archivo viaja como cuerpo del pedido, con su tipo en Content-Type. El nombre va en una cabecera: la URL queda en los registros."""
    chat = _exigir(controlador)
    _limitar(request, "enviar", ENVIOS_POR_MINUTO)
    tipo = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    contenido = await _leer_cuerpo(request)
    if not archivo_admitido(tipo, contenido):
        raise HTTPException(status_code=415, detail="Solo se aceptan fotos (JPG, PNG, WebP) y PDF.")
    archivo = ArchivoRecibido(nombre_limpio(unquote(nombre)), tipo, contenido)
    origen = OrigenChatDTO(pagina_origen=pagina_origen).atributos()
    cupo = _Cupo(request, "nueva", CONVERSACIONES_POR_HORA)
    try:
        envio = await chat.enviar_archivo(leer_sesion(cookie), archivo, origen, cupo.tomar)
    except DemasiadasConversacionesError:
        raise HTTPException(status_code=429, detail="Demasiadas conversaciones nuevas.") from None
    except EnvioFallidoError as falla:
        return _tras_la_falla(_sin_servicio(), falla, cupo)
    return _responder(envio)
