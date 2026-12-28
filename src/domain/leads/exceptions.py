"""src/domain/leads/exceptions.py — Fallas al pasar una consulta al CRM. Ningún mensaje lleva datos de la persona."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from src.domain.common.exceptions import DomainError


class CrmNoDisponibleError(DomainError):
    """Es seguro que el CRM no procesó el pedido: se puede repetir."""


class CrmRechazoError(DomainError):
    """El CRM no acepta esta consulta: repetirla daría lo mismo."""


class CrmInciertoError(DomainError):
    """Se cortó a mitad de camino: pudo haberse procesado."""
