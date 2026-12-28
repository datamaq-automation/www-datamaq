"""src/application/chat/use_cases/pasar_por_inactividad.py — El visitante dejó de contestar: que siga una persona (#353)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
from collections.abc import Callable
from datetime import datetime, timedelta

from src.application.chat.mappers.chat_mapper import estado_desde_atributos
from src.application.chat.use_cases.avisar_pase import AvisarPase
from src.domain.chat.entities import ConversacionLeida, Espera, EstadoChat, Paso, titulo_de_linea
from src.domain.chat.ports import ConversacionesGateway, EsperasRepository, SeguimientoGateway

logger = logging.getLogger(__name__)

PLAZO_DE_TOMA = timedelta(minutes=5)
"""Más que lo que tardan los pedidos a Chatwoot con sus reintentos. Si el proceso se corta, después se retoma."""
VIGENCIA = timedelta(hours=24)
"""Lo vencido hace más tiempo (el sitio estuvo apagado) no se pasa: llegaría todo junto."""
MARCA_DE_PASE = "bot_pase_inactividad"
"""Atributo de la conversación: último mensaje del visitante cuando se empezó a pasar. Evita repetir nota y pase."""
_FALTABA = {
    Paso.INICIO: "qué necesita",
    Paso.CONTACTO: "un teléfono o email",
    Paso.LINEA: "el servicio",
    Paso.LOCALIDAD: "la localidad",
    Paso.NOMBRE: "el nombre",
    Paso.EMPRESA: "la empresa",
    Paso.DESCRIPCION: "la descripción de lo que necesita",
}


def nota_de_pase(estado: EstadoChat, minutos: int) -> str:
    """Nota privada: la ve el equipo, nunca el visitante."""
    datos = (
        ("Consulta", estado.descripcion),
        ("Contacto", estado.contacto),
        ("Servicio", titulo_de_linea(estado.linea) if estado.linea else ""),
        ("Localidad", estado.localidad),
        ("Nombre", estado.nombre),
        ("Empresa", estado.empresa),
    )
    dichos = [f"- {rotulo}: {valor}" for rotulo, valor in datos if valor]
    lineas = [f"Quedó a medias: el visitante no contestó en {minutos} minutos."]
    if estado.paso in _FALTABA:
        lineas.append(f"El robot esperaba: {_FALTABA[estado.paso]}.")
    lineas += ["Lo que alcanzó a decir:", *dichos] if dichos else ["No alcanzó a dejar ningún dato."]
    return "\n".join(lineas)


def _pase_empezado(leida: ConversacionLeida) -> bool:
    """La marca es de este pase, y no de uno anterior: el visitante no volvió a escribir."""
    ultimo = estado_desde_atributos(leida.atributos).ultimo_mensaje
    return bool(ultimo) and leida.atributos.get(MARCA_DE_PASE) == ultimo


class PasarPorInactividad:
    """Vuelve a mirar una conversación con la espera vencida y, si sigue igual, la pasa a una persona."""

    def __init__(
        self,
        conversaciones: ConversacionesGateway,
        seguimiento: SeguimientoGateway,
        esperas: EsperasRepository,
        avisos: AvisarPase,
        ahora: Callable[[], datetime],
        *,
        minutos: int,
        bandeja_id: int,
    ) -> None:
        self._conversaciones = conversaciones
        self._seguimiento = seguimiento
        self._esperas = esperas
        self._avisos = avisos
        self._ahora = ahora
        self._minutos = minutos
        self._bandeja_id = bandeja_id
        self._avisadas: set[Espera] = set()
        """Con el correo enviado y la espera sin borrar, porque falló la base."""

    async def tomar(self) -> Espera | None:
        return await self._esperas.tomar_vencida(self._ahora(), PLAZO_DE_TOMA)

    async def descartar_viejas(self) -> None:
        descartadas = await self._esperas.descartar_anteriores(self._ahora() - VIGENCIA)
        if descartadas:
            logger.warning("[Chat] Esperas de más de 24 horas descartadas sin pasar: %s", descartadas)

    async def ejecutar(self, espera: Espera, hay_mensaje: Callable[[], bool] = lambda: False) -> datetime | None:
        """Devuelve cuándo quedó abierta para una persona, o None si no hubo que pasarla. Si Chatwoot no responde lanza,
        y la espera queda tomada: se reintenta al vencer el plazo.

        `hay_mensaje`: entró uno que espera su turno. La nota puede taparlo en Chatwoot, que la cuenta como mensaje."""
        leida = await self._seguimiento.leer(espera.conversacion_id)
        if leida is None:
            return await self._soltar(espera)
        if leida.bandeja_id != self._bandeja_id:
            logger.warning(
                "[Chat] La conversación %s no se sigue: es de la bandeja %s y CHATWOOT_INBOX_ID es %s",
                leida.id,
                leida.bandeja_id,
                self._bandeja_id,
            )
            return await self._soltar(espera)
        if leida.estado != "pending":
            return await self._ya_no_es_del_robot(espera, leida)
        if not _pase_empezado(leida):
            if self._hablo_hace_poco(leida):
                limite = (leida.ultimo_mensaje or self._ahora()) + timedelta(minutes=self._minutos)
                await self._esperas.postergar(espera, limite)
                return None
            await self._anotar(espera.conversacion_id, estado_desde_atributos(leida.atributos))
            if not await self._sigue_igual(leida):
                return await self._soltar(espera)
        if hay_mensaje():
            return await self._esperas.postergar(espera, self._ahora() + timedelta(minutes=self._minutos))
        return await self._pasar(espera)

    async def _ya_no_es_del_robot(self, espera: Espera, leida: ConversacionLeida) -> None:
        if leida.estado == "open" and _pase_empezado(leida):
            # Se cortó después de abrirla: faltaba el correo.
            await self._avisar(espera)
        await self._soltar(espera)
        self._avisadas.discard(espera)

    async def _avisar(self, espera: Espera) -> None:
        if espera not in self._avisadas:
            await self._avisos.inactividad(espera.conversacion_id, self._minutos)
            self._avisadas.add(espera)

    async def _soltar(self, espera: Espera) -> None:
        await self._esperas.borrar(espera)

    def _hablo_hace_poco(self, leida: ConversacionLeida) -> bool:
        if leida.ultimo_mensaje is None:
            return False
        return self._ahora() - leida.ultimo_mensaje < timedelta(minutes=self._minutos)

    async def _anotar(self, conversacion_id: int, estado: EstadoChat) -> None:
        """Que falle la nota o la marca no puede dejar a la persona sin atención."""
        try:
            await self._seguimiento.anotar(conversacion_id, nota_de_pase(estado, self._minutos))
        except Exception as exc:  # noqa: BLE001
            logger.warning("[Chat] Sin nota en la conversación %s: %s", conversacion_id, type(exc).__name__)
        try:
            await self._conversaciones.guardar_atributos(conversacion_id, {MARCA_DE_PASE: estado.ultimo_mensaje})
        except Exception as exc:  # noqa: BLE001
            logger.warning("[Chat] Sin marca en la conversación %s: %s", conversacion_id, type(exc).__name__)

    async def _sigue_igual(self, antes: ConversacionLeida) -> bool:
        """Justo antes de abrirla: pudo tomarla una persona, o el visitante pudo contestar."""
        ahora = await self._seguimiento.leer(antes.id)
        if ahora is None or ahora.estado != "pending":
            return False
        return not ahora.habla_el_visitante or ahora.ultimo_mensaje == antes.ultimo_mensaje

    async def _pasar(self, espera: Espera) -> datetime:
        await self._conversaciones.derivar(espera.conversacion_id, [])
        # La hora de antes del correo, que puede demorar: en el medio, una persona ya pudo devolvérsela al robot.
        cuando = self._ahora()
        # La misma línea que escribe AtenderMensaje: sin ella, medir_contencion la contaría como resuelta por el robot.
        logger.info("[Chat] Vuelta: conversacion=%s derivada=si faqs=-", espera.conversacion_id)
        await self._avisar(espera)
        try:
            await self._soltar(espera)
            self._avisadas.discard(espera)
        except Exception as exc:  # noqa: BLE001
            # Ya está abierta: quien llama tiene que saberlo. La espera se borra al retomarla.
            logger.warning("[Chat] Espera sin borrar, conversación %s: %s", espera.conversacion_id, type(exc).__name__)
        return cuando
