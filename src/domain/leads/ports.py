"""src/domain/leads/ports.py — Puertos de salida de leads: notificación y persistencia."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from abc import ABC, abstractmethod
from collections.abc import Collection, Sequence
from datetime import datetime

from src.domain.leads.entities import AvisoPendiente, ConsultaParaCrm, EstadoCrm, Lead, VinculoCrm
from src.domain.leads.services.retencion import RegistroRetencion


class NotificationGateway(ABC):
    """Puerto de salida para notificaciones de leads y eventos comerciales."""

    es_alerta_al_equipo: bool = True
    """False en canales de medición o integración: que entreguen no significa que el equipo se enteró."""
    nombre: str = ""
    """Identifica al canal para no repetirlo si ya entregó. Vacío: se repite en cada intento."""

    @abstractmethod
    async def notify_lead(self, lead_data: dict[str, object]) -> dict[str, object]:
        """Notifica un nuevo lead completo de formulario al equipo comercial."""
        raise NotImplementedError

    async def notify_whatsapp_click(self, click_data: dict[str, object]) -> dict[str, object]:
        """Notifica un evento de clic en botón o CTA de WhatsApp."""
        return {"status": "skipped", "reason": "unsupported_channel"}

    async def notify_direct_contact(self, contact_data: dict[str, object]) -> dict[str, object]:
        """Notifica un evento de clic o copia de email/teléfono de contacto directo."""
        return {"status": "skipped", "reason": "unsupported_channel"}

    async def avisar_al_equipo(self, asunto: str, cuerpo: str, salvo: Collection[str] = ()) -> bool:
        """Manda un texto interno que no es una consulta, menos por los canales de `salvo`. False o una excepción si no salió."""
        return False


class LeadRepository(ABC):
    """Interfaz que deben implementar los repositorios de leads."""

    @abstractmethod
    async def save(self, lead: Lead) -> None:
        """Persiste un lead en el almacén de datos."""
        raise NotImplementedError

    async def enqueue_outbox(
        self,
        lead_id: str,
        notification_payload: dict[str, object],
        channel: str = "telegram",
    ) -> int | None:
        """Encola una notificación en el outbox transaccional."""
        return None

    async def save_with_outbox(
        self,
        lead: Lead,
        notification_payload: dict[str, object],
        channel: str = "telegram",
        submission_key: str | None = None,
        *,
        abrir_conversacion: bool = False,
    ) -> int | None:
        """Persiste el lead y su notificación pendiente en una única transacción atómica.

        Con `abrir_conversacion` deja además pendiente su conversación en el CRM (ConsultasCrmRepository).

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

    async def mark_outbox_failed(
        self,
        outbox_id: int,
        error_message: str,
        max_attempts: int = 5,
        payload: dict[str, object] | None = None,
    ) -> None:
        """Registra un fallo de despacho e incrementa el contador de intentos. `payload` reemplaza al guardado."""
        pass

    async def get_pending_outbox(
        self, limit: int = 10, max_attempts: int = 5, min_age_s: int = 0, esperas_min: Sequence[int] = ()
    ) -> list[AvisoPendiente]:
        """Recupera notificaciones pendientes. `esperas_min`: minutos desde el último intento, según cuántos hubo."""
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


class ConsultasCrmRepository(ABC):
    """Consultas del formulario que esperan su conversación en el CRM."""

    @abstractmethod
    async def tomar(self) -> ConsultaParaCrm | None:
        """La más vieja que ya se puede intentar. Nadie más la recibe hasta que pase la espera entre intentos."""
        raise NotImplementedError

    @abstractmethod
    async def pasar_a(
        self, consulta: ConsultaParaCrm, estado: EstadoCrm, motivo: str = "", vinculo: VinculoCrm | None = None
    ) -> bool:
        """False si la fila ya no es de este intento. `motivo` nunca lleva datos de la persona. Sin `vinculo`, queda
        el que tenía."""
        raise NotImplementedError

    @abstractmethod
    async def cerrar_vencida(self) -> tuple[str, EstadoCrm] | None:
        """Cierra una que quedó a mitad de camino o agotó el plazo. Devuelve su lead y su estado."""
        raise NotImplementedError


class CrmGateway(ABC):
    """El CRM donde se contestan las consultas del formulario."""

    @abstractmethod
    async def crear_contacto(self, consulta: ConsultaParaCrm) -> VinculoCrm:
        """Repetirlo devuelve el mismo contacto. Lanza CrmNoDisponibleError o CrmRechazoError."""
        raise NotImplementedError

    @abstractmethod
    async def crear_conversacion(self, vinculo: VinculoCrm, consulta: ConsultaParaCrm) -> VinculoCrm:
        """No le escribe a la persona. Repetirlo crea otra: con CrmInciertoError no hay que reintentar."""
        raise NotImplementedError
