"""src/domain/leads/repositories.py — Contrato de repositorio para la persistencia de leads."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from src.domain.leads.entities import Lead
from src.domain.leads.retencion import RegistroRetencion


class DuplicateSubmissionError(Exception):
    """La clave de envío ya fue procesada: el lead original es `lead_id`.

    No es un fallo de persistencia: el visitante reintentó un envío que ya quedó registrado.
    """

    def __init__(self, lead_id: str) -> None:
        super().__init__("submission_key ya procesada")
        self.lead_id = lead_id


class LeadRepository(ABC):
    """Interfaz que deben implementar los repositorios de leads."""

    @abstractmethod
    async def save(self, lead: Lead) -> None:
        """Persiste un lead en el almacén de datos."""
        raise NotImplementedError

    async def enqueue_outbox(
        self,
        lead_id: str,
        notification_payload: dict[str, Any],
        channel: str = "telegram",
    ) -> int | None:
        """Encola una notificación en el outbox transaccional."""
        return None

    async def save_with_outbox(
        self,
        lead: Lead,
        notification_payload: dict[str, Any],
        channel: str = "telegram",
        submission_key: str | None = None,
    ) -> int | None:
        """Persiste el lead y su notificación pendiente en una única transacción atómica.

        Las implementaciones DEBEN ser atómicas: si la confirmación falla, no queda ni el lead
        ni la fila del outbox ni la clave de envío. Si `submission_key` ya existe, lanza
        DuplicateSubmissionError y no escribe nada. No hay versión por defecto no atómica (save + enqueue por separado
        dejaba leads sin alerta si fallaba el segundo paso), así que se lanza NotImplementedError.
        """
        raise NotImplementedError("save_with_outbox debe implementarse de forma atómica")

    async def listar_para_retencion(self, creados_antes: datetime) -> list[RegistroRetencion]:
        """Fechas de los leads aún sin anonimizar creados antes de `creados_antes` (sin datos personales)."""
        raise NotImplementedError

    async def anonimizar(self, ids: list[str], ahora: datetime) -> int:
        """Vacía los datos personales y los identificadores de clic de esos leads. Idempotente. Devuelve cuántos."""
        raise NotImplementedError

    async def marcar_convertida(self, cuando: datetime, lead_id: str | None = None, email: str | None = None) -> int:
        """Marca como convertida(s) la consulta por id o por email. Devuelve cuántas filas cambió."""
        raise NotImplementedError

    async def mark_outbox_sent(self, outbox_id: int) -> None:
        """Marca una notificación del outbox como enviada exitosamente."""
        pass

    async def mark_outbox_failed(self, outbox_id: int, error_message: str, max_attempts: int = 5) -> None:
        """Registra un fallo de despacho e incrementa el contador de intentos."""
        pass

    async def get_pending_outbox(
        self, limit: int = 10, max_attempts: int = 5, min_age_s: int = 0
    ) -> list[dict[str, Any]]:
        """Recupera notificaciones pendientes de despacho del outbox."""
        return []

    async def is_healthy(self) -> bool:
        """Verifica la conectividad con el almacén de datos (True por defecto en repositorios base/memoria)."""
        return True

    async def find_recent_contacts(self, since: datetime) -> list[tuple[str, str | None, str | None]]:
        """Devuelve (lead_id, email, phone) de los leads creados desde `since`, para el respaldo de deduplicación."""
        return []

    async def completar_por_clave(self, submission_key: str, lead: Lead) -> int:
        """Actualiza nombre, empresa, mensaje, localidad y servicio del lead de esa clave de envío."""
        return 0

    async def purge_submission_keys(self, older_than: datetime) -> int:
        """Borra las claves de envío anteriores a `older_than`. Devuelve la cantidad borrada."""
        return 0
