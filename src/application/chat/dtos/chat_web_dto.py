"""src/application/chat/dtos/chat_web_dto.py — Lo que manda el panel de chat del sitio."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

Texto = Annotated[str, Field(min_length=1, max_length=2000)]


class OrigenChatDTO(BaseModel):
    """De dónde viene la visita. Son los atributos que ya lee el bot; cualquier otro se descarta."""

    model_config = ConfigDict(extra="ignore")

    pagina_origen: str = Field(default="", max_length=300)
    utm_campaign: str = Field(default="", max_length=200)
    localidad: str = Field(default="", max_length=120)
    linea: str = Field(default="", max_length=60)

    def atributos(self) -> dict[str, str]:
        return {clave: valor for clave, valor in self.model_dump().items() if valor}


class MensajeWebDTO(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)

    texto: Texto
    pendientes: list[Texto] = Field(default_factory=list[Texto], max_length=5)
    """Mensajes anteriores que no llegaron. Solo se usan si este tampoco llega y hay que registrar la consulta."""
    contacto: str = Field(default="", max_length=200)
    """El de una consulta que ya se registró sin el CRM."""
    origen: OrigenChatDTO = Field(default_factory=OrigenChatDTO)
