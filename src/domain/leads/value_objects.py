"""src/domain/leads/value_objects.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re
import uuid
from dataclasses import dataclass, field

_EMAIL_REGEX: re.Pattern[str] = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

_DIGITOS_MINIMOS_TELEFONO = 6


def tiene_medio_de_contacto(email: str | None, telefono: str | None) -> bool:
    """Una consulta se puede responder si trae un email o un teléfono; con uno alcanza (#277)."""
    if email and email.strip():
        return True
    return sum(c.isdigit() for c in telefono or "") >= _DIGITOS_MINIMOS_TELEFONO


@dataclass(frozen=True)
class ContactInfo:
    """Value Object con los datos de contacto de un lead."""

    name: str
    first_name: str | None = None
    last_name: str | None = None
    email: str | None = None
    phone: str | None = None
    company: str | None = None

    def __post_init__(self) -> None:
        if self.email is not None and not _EMAIL_REGEX.match(self.email):
            raise ValueError(f"Email inválido: '{self.email}'.")


@dataclass(frozen=True)
class LeadSubmissionResult:
    """Resultado inmutable de un envío de lead.

    Attributes:
        status: Estado general de la operación ("success" o "partial_success").
        lead_id: Identificador del lead persistido.
        notifications: Canales de notificación que se ejecutaron correctamente.
        errors: Errores ocurridos durante notificaciones u otras acciones no críticas.
        request_id: Identificador único de la solicitud de procesamiento.
    """

    status: str
    lead_id: str
    notifications: list[str] = field(default_factory=lambda: list[str]())
    errors: list[str] = field(default_factory=lambda: list[str]())
    request_id: str = field(default_factory=lambda: f"req_{uuid.uuid4().hex[:8]}")

    @property
    def submission_id(self) -> str:
        return self.lead_id

    @property
    def submit_status(self) -> str:
        return self.status


class DuplicateSubmissionError(Exception):
    """La clave de envío ya fue procesada: el lead original es `lead_id`.

    No es un fallo de persistencia: el visitante reintentó un envío que ya quedó registrado.
    """

    def __init__(self, lead_id: str) -> None:
        super().__init__("submission_key ya procesada")
        self.lead_id = lead_id
