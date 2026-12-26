"""src/application/chat/use_cases/registrar_sin_chat.py — Registra la consulta del chat cuando el CRM no responde."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
import uuid
from collections.abc import Callable, Sequence

from src.application.leads.use_cases.submit_lead import SubmitLeadInput, SubmitLeadUseCase
from src.domain.chat.entities import titulo_de_linea

logger = logging.getLogger(__name__)

AVISO = "[El chat no respondía: esta consulta no está en la bandeja, contestala por este contacto]"


class RegistrarSinChat:
    """Guarda en la base de la web lo que la persona escribió, si dejó un teléfono o un correo."""

    def __init__(self, buscar_contacto: Callable[[str], str], submit_lead: SubmitLeadUseCase) -> None:
        self._buscar_contacto = buscar_contacto
        self._submit_lead = submit_lead

    async def ejecutar(self, textos: Sequence[str], origen: dict[str, str], permitido: Callable[[], bool]) -> str:
        """`textos`: lo que no llegó al CRM, del más viejo al más nuevo. Devuelve el contacto, o vacío si no quedó guardado."""
        contacto = next((c for c in map(self._buscar_contacto, reversed(textos)) if c), "")
        if not contacto or not permitido():
            return ""
        es_email = "@" in contacto
        resultado = await self._submit_lead.execute(
            SubmitLeadInput(
                name="Visitante del chat",
                comment="\n".join([AVISO, *textos]),
                email=contacto if es_email else None,
                phone=None if es_email else contacto,
                preferred_contact_channel="email" if es_email else "whatsapp",
                page_location=origen.get("pagina_origen"),
                geographic_location=origen.get("localidad"),
                servicio_interes=titulo_de_linea(origen["linea"]) if origen.get("linea") else None,
                utm_campaign=origen.get("utm_campaign"),
                lead_source="chat",
                # Clave propia: con el respaldo por contacto, una segunda consulta se descartaría por repetida.
                # Sin prefijo: la columna admite 36 caracteres.
                submission_key=str(uuid.uuid4()),
            )
        )
        logger.info("[Chat] Consulta registrada sin el CRM: estado=%s", resultado.status)
        return contacto if resultado.status in {"success", "partial_success"} else ""
