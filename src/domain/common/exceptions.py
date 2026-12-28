"""src/domain/common/exceptions.py — Excepciones de dominio transversales."""
# SPDX-License-Identifier: AGPL-3.0-or-later


class DomainError(Exception):
    """Excepción base para errores de dominio."""

    pass


class EntityNotFoundError(DomainError):
    """Lanzada cuando una entidad solicitada no existe."""

    pass


class ValidationError(DomainError):
    """Lanzada cuando fallan las invariantes de dominio."""

    pass


class DatosIlegiblesError(DomainError, ValueError):
    """Lanzada cuando un archivo de data/ no se puede interpretar."""

    pass
