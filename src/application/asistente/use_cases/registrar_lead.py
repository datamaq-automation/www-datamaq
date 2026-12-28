"""src/application/asistente/use_cases/registrar_lead.py — Módulo asistente DataMaq."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from src.application.leads.use_cases.submit_lead import SubmitLeadInput, SubmitLeadUseCase
from src.domain.asistente.entities import Conversacion, contacto_recibido, resumen
from src.domain.asistente.ports import CanalChatwootGateway, ConversacionesRepository


@dataclass(frozen=True, slots=True)
class RegistrarLeadAsistenteInput:
    """Datos de contacto enviados desde el widget del asistente."""

    sesion_id: str
    nombre: str
    email: str | None = None
    celular: str | None = None
    empresa: str | None = None
    pagina: str | None = None


@dataclass(frozen=True, slots=True)
class RegistrarLeadAsistenteResult:
    """Resultado del registro del lead y cierre de la conversación."""

    registrado: bool
    estado: str
    mensaje: str


def _limpio(valor: str | None) -> str | None:
    """Sin espacios alrededor. Un dato ausente o vacío queda en None."""
    return valor.strip() if valor else None


class RegistrarLeadAsistenteUseCase:
    """Conecta el cierre del asistente con SubmitLeadUseCase y Chatwoot."""

    def __init__(
        self,
        repositorio: ConversacionesRepository,
        submit_lead: SubmitLeadUseCase,
        ahora: Callable[[], datetime],
        chatwoot: CanalChatwootGateway | None = None,
    ) -> None:
        self._repo = repositorio
        self._submit_lead = submit_lead
        self._ahora = ahora
        self._chatwoot = chatwoot

    async def execute(self, datos: RegistrarLeadAsistenteInput) -> RegistrarLeadAsistenteResult:
        """Persiste el lead en el sistema principal y actualiza el estado de conversación."""
        conv = self._repo.obtener(datos.sesion_id) or Conversacion()
        resumen_txt = resumen(conv.slots)
        comentario = f"Consulta desde Asistente Web ({resumen_txt}). Tarifa: {conv.slots.tarifa or 'no informada'}."

        lead_input = SubmitLeadInput(
            name=datos.nombre.strip(),
            comment=comentario,
            email=_limpio(datos.email),
            phone=_limpio(datos.celular),
            company=_limpio(datos.empresa),
            geographic_location=conv.slots.zona,
            servicio_interes=conv.slots.servicio,
            page_location=datos.pagina,
            lead_source="asistente_conversacional",
        )
        resultado = await self._submit_lead.execute(lead_input)

        paso = contacto_recibido(conv)
        self._repo.guardar(datos.sesion_id, paso.conversacion, self._ahora())

        self._avisar_a_chatwoot(datos, conv, resumen_txt)
        return RegistrarLeadAsistenteResult(
            registrado=resultado.status in {"queued", "sent", "ok", "accepted", "saved"} or bool(resultado.lead_id),
            estado=paso.conversacion.estado,
            mensaje=f"Lead registrado ({resultado.lead_id})",
        )

    def _avisar_a_chatwoot(self, datos: RegistrarLeadAsistenteInput, conv: Conversacion, resumen_txt: str) -> None:
        if self._chatwoot is None:
            return
        self._chatwoot.actualizar_contacto(
            datos.sesion_id,
            nombre=datos.nombre.strip(),
            email=_limpio(datos.email) or "",
            celular=_limpio(datos.celular) or "",
            atributos={
                "servicio_interes": conv.slots.servicio or "",
                "tarifa": conv.slots.tarifa or "",
                "zona": conv.slots.zona or "",
            },
        )
        self._chatwoot.enviar_mensaje(
            datos.sesion_id,
            f"[Asistente] Contacto registrado: {datos.nombre.strip()} ({resumen_txt})",
        )
