"""src/domain/leads/entities.py — Entidad de dominio Lead del sistema de captación de leads."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from src.domain.leads.value_objects import ContactInfo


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
        **kwargs: Any,
    ) -> "Lead":
        """Crea una instancia de Lead con un id nuevo."""
        return cls(
            id=uuid4(),
            contact=contact,
            comment=comment,
            preferred_contact_channel=preferred_contact_channel,
            **kwargs,
        )
