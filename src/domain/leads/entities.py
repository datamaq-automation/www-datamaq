"""src/domain/leads/entities.py — Entidad de dominio Lead del sistema de captación de leads."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import TypedDict, Unpack
from uuid import UUID, uuid4

from src.domain.leads.value_objects import ContactInfo


class AtribucionDelLead(TypedDict, total=False):
    """De dónde vino la persona."""

    gclid: str | None
    gbraid: str | None
    wbraid: str | None
    utm_source: str | None
    utm_medium: str | None
    utm_campaign: str | None
    raw_referrer: str | None


class DatosDelLead(AtribucionDelLead, total=False):
    """Campos opcionales de `Lead.create`."""

    page_location: str | None
    traffic_source: str | None
    user_agent: str | None
    geographic_location: str | None
    created_at: datetime
    captcha_token: str | None
    fbclid: str | None
    lead_source: str | None
    landing_slug: str | None
    cta_element: str | None
    distribuidora: str | None
    potencia_kw: str | None
    servicio_interes: str | None
    utm_term: str | None
    utm_content: str | None
    status: str
    contacted_at: datetime | None
    quoted_at: datetime | None
    closed_at: datetime | None
    rejection_reason: str | None


@dataclass
class Lead:
    """Lead captado a través del formulario de contacto."""

    id: UUID
    contact: ContactInfo
    comment: str
    preferred_contact_channel: str = "whatsapp"
    page_location: str | None = None
    traffic_source: str | None = None
    user_agent: str | None = None
    geographic_location: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    captcha_token: str | None = None
    gclid: str | None = None
    gbraid: str | None = None
    wbraid: str | None = None
    fbclid: str | None = None
    utm_source: str | None = None
    utm_medium: str | None = None
    utm_campaign: str | None = None
    lead_source: str | None = None
    raw_referrer: str | None = None
    landing_slug: str | None = None
    cta_element: str | None = None
    distribuidora: str | None = None
    potencia_kw: str | None = None
    servicio_interes: str | None = None
    utm_term: str | None = None
    utm_content: str | None = None
    status: str = "nuevo"
    contacted_at: datetime | None = None
    quoted_at: datetime | None = None
    closed_at: datetime | None = None
    rejection_reason: str | None = None

    @classmethod
    def create(
        cls,
        contact: ContactInfo,
        comment: str,
        preferred_contact_channel: str = "whatsapp",
        **datos: Unpack[DatosDelLead],
    ) -> "Lead":
        """Crea una instancia de Lead con un id nuevo."""
        return cls(
            id=uuid4(),
            contact=contact,
            comment=comment,
            preferred_contact_channel=preferred_contact_channel,
            **datos,
        )


class AvisoPendiente(TypedDict):
    """Un aviso guardado en el outbox que todavía no salió."""

    id: int
    lead_id: str
    payload: str


class EstadoCrm(StrEnum):
    """Estados propios en la tabla de avisos: el proceso que los reenvía toma solo `pending` y no ve estas filas."""

    PENDIENTE = "crm_pending"
    CREANDO = "crm_sending"
    CREADA = "sent"
    INCIERTA = "crm_uncertain"
    """Se cortó a mitad de camino: pudo haberse creado. No se reintenta, para no duplicarla."""
    FALLIDA = "failed"


@dataclass(frozen=True)
class VinculoCrm:
    """Lo que la consulta creó en el CRM, para poder borrarlo con ella. Los números se repiten entre cuentas."""

    cuenta: str
    contacto: int
    conversacion: int | None = None


@dataclass(frozen=True)
class ConsultaParaCrm:
    """Una consulta del formulario que todavía no tiene conversación en el CRM."""

    pendiente_id: int
    intento: int
    lead_id: str
    nombre: str
    mensaje: str
    email: str | None = None
    telefono: str | None = None
    empresa: str | None = None
    servicio: str | None = None
    pagina: str | None = None
    origen: str | None = None
