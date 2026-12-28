"""src/infrastructure/persistence/repositories/lead_repository_mysql.py"""
# SPDX-License-Identifier: AGPL-3.0-or-later

from collections.abc import Sequence
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from typing import Any, cast

from sqlalchemy import bindparam, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine, create_async_engine

from src.domain.leads.entities import AvisoPendiente, Lead
from src.domain.leads.ports import LeadRepository
from src.domain.leads.services.retencion import RegistroRetencion
from src.domain.leads.value_objects import DuplicateSubmissionError
from src.infrastructure.persistence.models.leads import Base
from src.infrastructure.persistence.repositories.consultas_crm_repository import encolar_consulta
from src.infrastructure.persistence.repositories.largos import ajustar_a_columnas, clave_que_entra, serializar_aviso
from src.infrastructure.settings.config import config
from src.infrastructure.settings.logger import setup_logger

logger = setup_logger(config.LOGGER_NAME, debug=config.DEBUG)

_INSERT_SQL = text("""
    INSERT INTO leads (id, name, first_name, last_name, email, phone, company, comment,
                       preferred_contact_channel, page_location, traffic_source, user_agent,
                       geographic_location, created_at,
                       gclid, gbraid, wbraid, fbclid, utm_source, utm_medium, utm_campaign, lead_source, raw_referrer,
                       landing_slug, cta_element, distribuidora, potencia_kw, servicio_interes,
                       utm_term, utm_content, status, contacted_at, quoted_at, closed_at,
                       rejection_reason)
    VALUES (:id, :name, :first_name, :last_name, :email, :phone, :company, :comment,
            :preferred_contact_channel, :page_location, :traffic_source, :user_agent,
            :geographic_location, :created_at,
            :gclid, :gbraid, :wbraid, :fbclid, :utm_source, :utm_medium, :utm_campaign, :lead_source, :raw_referrer,
            :landing_slug, :cta_element, :distribuidora, :potencia_kw, :servicio_interes,
            :utm_term, :utm_content, :status, :contacted_at, :quoted_at, :closed_at,
            :rejection_reason)
""")

# Columnas del INSERT de leads, para verificar el esquema en el health check.
_COLUMNAS_INSERT: tuple[str, ...] = tuple(
    c.strip() for c in _INSERT_SQL.text.split("(", 1)[1].split(")", 1)[0].replace("\n", " ").split(",")
)


def _columnas_faltantes_en_leads(sync_conn: Any) -> list[str]:
    """Columnas del INSERT que no existen en `leads`. Sin la tabla, lista vacía: `save` la crea completa."""
    inspector = inspect(sync_conn)
    if not inspector.has_table("leads"):
        return []
    existentes = {columna["name"] for columna in inspector.get_columns("leads")}
    return [c for c in _COLUMNAS_INSERT if c not in existentes]


_INSERT_OUTBOX_SQL = text("""
    INSERT INTO lead_notifications_outbox (lead_id, channel, payload, status, attempts, created_at)
    VALUES (:lead_id, :channel, :payload, 'pending', 0, CURRENT_TIMESTAMP)
""")

_MARK_OUTBOX_SENT_SQL = text("""
    UPDATE lead_notifications_outbox
    SET status = 'sent', sent_at = CURRENT_TIMESTAMP, error_message = NULL
    WHERE id = :id
""")

# `status` va antes que `attempts`: MySQL asigna en orden y, al revés, contaría un intento de más.
_MARK_OUTBOX_FAILED_SQL = text("""
    UPDATE lead_notifications_outbox
    SET status = CASE WHEN attempts + 1 >= :max_attempts THEN 'failed' ELSE 'pending' END,
        attempts = attempts + 1,
        last_attempt_at = CURRENT_TIMESTAMP,
        error_message = :error_message,
        payload = COALESCE(:payload, payload)
    WHERE id = :id
""")

_SELECT_PENDING_OUTBOX_SQL = """
    SELECT id, lead_id, channel, payload, status, attempts, error_message, last_attempt_at, sent_at, created_at
    FROM lead_notifications_outbox
    WHERE status = 'pending' AND attempts < :max_attempts
      AND (attempts > 0 OR :cutoff IS NULL OR created_at <= :cutoff)
      {esperas}
    ORDER BY attempts, created_at
    LIMIT :limit
"""


def _filtro_de_esperas(esperas_min: Sequence[int], ahora: datetime) -> tuple[str, dict[str, str]]:
    """Condición SQL y sus parámetros: la fila con N intentos espera el valor N; pasado el último, ese se repite."""
    if not esperas_min:
        return "", {}
    ultimo = len(esperas_min)
    casos = [
        f"(attempts {'>=' if n == ultimo else '='} {n} AND last_attempt_at <= :espera_{n})"
        for n in range(1, ultimo + 1)
    ]
    cortes = {f"espera_{n}": _hora_sql(ahora - timedelta(minutes=m)) for n, m in enumerate(esperas_min, start=1)}
    return f"AND (attempts = 0 OR last_attempt_at IS NULL OR {' OR '.join(casos)})", cortes


def _hora_sql(hora: datetime) -> str:
    return hora.strftime("%Y-%m-%d %H:%M:%S")


# Debe quedar por debajo del wait_timeout de MySQL (300 s en producción).
MYSQL_POOL_RECYCLE_S = 240

# Engine singleton: se crea una sola vez al importar, no por request
_engine: AsyncEngine | None = None


_INSERT_SUBMISSION_SQL = text("""
    INSERT INTO lead_submissions (submission_key, lead_id, created_at)
    VALUES (:submission_key, :lead_id, :created_at)
""")

_SELECT_SUBMISSION_SQL = text("""
    SELECT lead_id FROM lead_submissions WHERE submission_key = :submission_key
""")

_SELECT_RECENT_CONTACTS_SQL = text("""
    SELECT id, email, phone FROM leads WHERE created_at >= :since
""")

_COMPLETAR_SQL = text("""
    UPDATE leads
       SET name = :name, company = :company, comment = :comment,
           geographic_location = :geographic_location, servicio_interes = :servicio_interes
     WHERE id IN (SELECT lead_id FROM lead_submissions WHERE submission_key = :submission_key)
""")

_PURGE_SUBMISSIONS_SQL = text("""
    DELETE FROM lead_submissions WHERE created_at < :cutoff
""")

_SELECT_RETENCION_SQL = text("""
    SELECT id, created_at, contacted_at, quoted_at, closed_at, converted_at
    FROM leads
    WHERE anonymized_at IS NULL AND created_at < :antes
""")

# Se vacían los datos personales y los identificadores de clic. Se conservan la fecha, el origen (utm_*,
# lead_source, traffic_source, landing_slug), la línea (servicio_interes), la localidad (geographic_location),
# la distribuidora y la potencia, para las estadísticas. La tabla leads no guarda IP.
_ANONIMIZAR_LEADS_SQL = text("""
    UPDATE leads
    SET name = '[anonimizado]', comment = '[anonimizado]',
        first_name = NULL, last_name = NULL, email = NULL, phone = NULL, company = NULL,
        gclid = NULL, gbraid = NULL, wbraid = NULL, fbclid = NULL,
        page_location = NULL, raw_referrer = NULL, user_agent = NULL, captcha_token = NULL,
        rejection_reason = NULL, anonymized_at = :ahora
    WHERE id IN :ids AND anonymized_at IS NULL
""").bindparams(bindparam("ids", expanding=True))

# El payload del outbox repite nombre, teléfono, correo y mensaje del lead. El de Chatwoot no: guarda qué
# conversación abrió la consulta, y hace falta justo ahora, para borrarla en el CRM.
_ANONIMIZAR_OUTBOX_SQL = text("""
    UPDATE lead_notifications_outbox SET payload = '{}', error_message = NULL
    WHERE lead_id IN :ids AND channel <> 'chatwoot'
""").bindparams(bindparam("ids", expanding=True))

_MARCAR_CONVERTIDA_SQL = text("""
    UPDATE leads SET converted_at = :cuando
    WHERE anonymized_at IS NULL AND ((:lead_id IS NOT NULL AND id = :lead_id) OR (:email IS NOT NULL AND email = :email))
""")


def _a_fecha(valor: Any) -> datetime | None:
    """SQLite devuelve las fechas de un SQL crudo como texto; MySQL, como datetime."""
    if valor is None or isinstance(valor, datetime):
        return valor
    return datetime.fromisoformat(str(valor))


def _get_engine() -> AsyncEngine:
    """Devuelve el engine singleton, creándolo la primera vez."""
    global _engine
    if _engine is None:
        db_url = config.require_database_url()
        # Con DEBUG se registran las consultas SQL, nunca sus valores: son datos personales.
        engine_kwargs: dict[str, Any] = {"echo": config.DEBUG, "hide_parameters": True}
        if "mysql" in db_url:
            engine_kwargs.update({"pool_size": 3, "max_overflow": 2, "pool_recycle": MYSQL_POOL_RECYCLE_S})
        _engine = create_async_engine(db_url, **engine_kwargs)
    return _engine


def engine_compartido() -> AsyncEngine:
    """El mismo pool para los demás repositorios de esta base."""
    return _get_engine()


async def cerrar_engine() -> None:
    """Cierra el pool. Los comandos lo llaman antes de que termine asyncio.run: si no, aiomysql intenta
    cerrar las conexiones con el loop ya cerrado ("RuntimeError: Event loop is closed")."""
    global _engine
    if _engine is not None:
        await _engine.dispose()
        _engine = None


def _utc_naive(dt: datetime) -> datetime:
    """Normaliza datetime aware a UTC naive para columnas DATETIME de SQLite/MySQL."""
    return dt.astimezone(UTC).replace(tzinfo=None) if dt.tzinfo is not None else dt


def _extract_lead_dict(lead: Lead) -> dict[str, Any]:
    """Serializa la entidad Lead a un diccionario listo para inserción SQL."""
    data = asdict(lead)
    data["id"] = str(lead.id)
    data["first_name"] = lead.contact.first_name
    data["last_name"] = lead.contact.last_name
    data["name"] = lead.contact.name
    data["email"] = lead.contact.email
    data["phone"] = lead.contact.phone
    data["company"] = lead.contact.company
    data["preferred_contact_channel"] = lead.preferred_contact_channel
    data["page_location"] = lead.page_location
    data["traffic_source"] = lead.traffic_source
    data["user_agent"] = lead.user_agent
    data["geographic_location"] = lead.geographic_location
    data["created_at"] = _utc_naive(lead.created_at)
    data["gclid"] = lead.gclid
    data["gbraid"] = lead.gbraid
    data["wbraid"] = lead.wbraid
    data["fbclid"] = lead.fbclid
    data["utm_source"] = lead.utm_source
    data["utm_medium"] = lead.utm_medium
    data["utm_campaign"] = lead.utm_campaign
    data["lead_source"] = lead.lead_source
    data["raw_referrer"] = lead.raw_referrer
    data["landing_slug"] = lead.landing_slug
    data["cta_element"] = lead.cta_element
    data["distribuidora"] = lead.distribuidora
    data["potencia_kw"] = lead.potencia_kw
    data["servicio_interes"] = lead.servicio_interes
    data["utm_term"] = lead.utm_term
    data["utm_content"] = lead.utm_content
    data["status"] = getattr(lead, "status", "nuevo") or "nuevo"
    data["contacted_at"] = getattr(lead, "contacted_at", None)
    data["quoted_at"] = getattr(lead, "quoted_at", None)
    data["closed_at"] = getattr(lead, "closed_at", None)
    data["rejection_reason"] = getattr(lead, "rejection_reason", None)
    ajustados, recortados = ajustar_a_columnas(data, Base.metadata.tables["leads"])
    if recortados:
        logger.warning("[LeadRepositorySQL] Lead %s: no entraban completos: %s", data["id"], ", ".join(recortados))
    return ajustados


def _outbox_params(lead_id: str, notification_payload: dict[str, Any], channel: str) -> dict[str, Any]:
    """Parámetros de _INSERT_OUTBOX_SQL: el payload se serializa a JSON una sola vez."""
    return {
        "lead_id": lead_id,
        "channel": channel,
        "payload": serializar_aviso(notification_payload),
    }


async def _rechazar_repetida(conn: AsyncConnection, submission_key: str) -> None:
    previa = (await conn.execute(_SELECT_SUBMISSION_SQL, {"submission_key": submission_key})).first()
    if previa is not None:
        raise DuplicateSubmissionError(str(previa[0]))


class LeadRepositorySQL(LeadRepository):
    """Implementación de LeadRepository con SQLAlchemy async y Outbox Pattern (ISO 9001 §8.2.3)."""

    def __init__(self) -> None:
        self._engine = _get_engine()

    async def save(self, lead: Lead) -> None:
        data = _extract_lead_dict(lead)
        logger.debug("[LeadRepositorySQL] Guardando lead %s", data["id"])
        async with self._engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            await conn.execute(_INSERT_SQL, data)
        logger.info("[LeadRepositorySQL] Lead %s guardado", data["id"])

    async def enqueue_outbox(
        self,
        lead_id: str,
        notification_payload: dict[str, Any],
        channel: str = "telegram",
    ) -> int | None:
        """Registra la notificación en el outbox para entrega confiable."""
        outbox_data = _outbox_params(lead_id, notification_payload, channel)
        async with self._engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            result = await conn.execute(_INSERT_OUTBOX_SQL, outbox_data)
            outbox_id = result.lastrowid
        logger.info("[LeadRepositorySQL] Outbox id=%s encolado para lead=%s", outbox_id, lead_id)
        return outbox_id

    async def save_with_outbox(
        self,
        lead: Lead,
        notification_payload: dict[str, Any],
        channel: str = "telegram",
        submission_key: str | None = None,
        *,
        abrir_conversacion: bool = False,
    ) -> int | None:
        """Inserta el lead, su fila de outbox y la clave de envío en una única transacción (ISO 9001 §8.2.3).

        Si la clave ya existe, lanza DuplicateSubmissionError sin escribir nada. Si el COMMIT o cualquier
        INSERT fallan, hay ROLLBACK: no queda ni el lead, ni la alerta, ni la clave, y el reintento se procesa
        como nuevo.
        """
        data = _extract_lead_dict(lead)
        submission_key = None if submission_key is None else clave_que_entra(submission_key)
        outbox_data = _outbox_params(str(lead.id), notification_payload, channel)
        logger.debug("[LeadRepositorySQL] Guardando lead y outbox atómicamente: lead=%s", data["id"])
        # create_all va en una transacción propia, antes de la atómica: en MySQL las sentencias DDL
        # hacen COMMIT implícito y romperían la atomicidad si corrieran dentro de ella.
        async with self._engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        try:
            async with self._engine.begin() as conn:
                if submission_key is not None:
                    await _rechazar_repetida(conn, submission_key)
                await conn.execute(_INSERT_SQL, data)
                result = await conn.execute(_INSERT_OUTBOX_SQL, outbox_data)
                outbox_id = result.lastrowid
                if abrir_conversacion:
                    await conn.execute(encolar_consulta(str(lead.id)))
                if submission_key is not None:
                    await conn.execute(
                        _INSERT_SUBMISSION_SQL,
                        {"submission_key": submission_key, "lead_id": str(lead.id), "created_at": data["created_at"]},
                    )
        except IntegrityError as exc:
            # Carrera: otro reintento insertó la misma clave entre el SELECT y el INSERT.
            if submission_key is None:
                raise
            original = await self._lead_de_clave(submission_key)
            raise DuplicateSubmissionError(original or str(lead.id)) from exc
        logger.info("[LeadRepositorySQL] Lead %s y outbox id=%s guardados atómicamente", data["id"], outbox_id)
        return outbox_id

    async def _lead_de_clave(self, submission_key: str) -> str | None:
        async with self._engine.connect() as conn:
            fila = (await conn.execute(_SELECT_SUBMISSION_SQL, {"submission_key": submission_key})).first()
        return str(fila[0]) if fila is not None else None

    async def find_recent_contacts(self, since: datetime) -> list[tuple[str, str | None, str | None]]:
        """Leads creados desde `since` como (id, email, phone), para el respaldo de deduplicación."""
        async with self._engine.connect() as conn:
            filas = (await conn.execute(_SELECT_RECENT_CONTACTS_SQL, {"since": _utc_naive(since)})).all()
        return [(str(fila[0]), fila[1], fila[2]) for fila in filas]

    async def completar_por_clave(self, submission_key: str, lead: Lead) -> int:
        data = _extract_lead_dict(lead)
        columnas = ("name", "company", "comment", "geographic_location", "servicio_interes")
        parametros = {columna: data[columna] for columna in columnas}
        async with self._engine.begin() as conn:
            resultado = await conn.execute(
                _COMPLETAR_SQL, {**parametros, "submission_key": clave_que_entra(submission_key)}
            )
            return int(resultado.rowcount or 0)

    async def purge_submission_keys(self, older_than: datetime) -> int:
        """Borra las claves de envío anteriores a `older_than` (retención). Devuelve la cantidad borrada."""
        async with self._engine.begin() as conn:
            resultado = await conn.execute(_PURGE_SUBMISSIONS_SQL, {"cutoff": _utc_naive(older_than)})
            return int(resultado.rowcount or 0)

    async def listar_para_retencion(self, creados_antes: datetime) -> list[RegistroRetencion]:
        """Fechas de los leads sin anonimizar creados antes de `creados_antes`. No trae datos personales."""
        async with self._engine.connect() as conn:
            filas = (await conn.execute(_SELECT_RETENCION_SQL, {"antes": _utc_naive(creados_antes)})).all()
        registros: list[RegistroRetencion] = []
        for fila in filas:
            creado = _a_fecha(fila[1])
            if creado is not None:
                registros.append(RegistroRetencion(str(fila[0]), creado, *(_a_fecha(f) for f in fila[2:6])))
        return registros

    async def anonimizar(self, ids: list[str], ahora: datetime) -> int:
        """Anonimiza esos leads y limpia el payload de sus notificaciones. Idempotente."""
        if not ids:
            return 0
        async with self._engine.begin() as conn:
            resultado = await conn.execute(_ANONIMIZAR_LEADS_SQL, {"ids": ids, "ahora": _utc_naive(ahora)})
            await conn.execute(_ANONIMIZAR_OUTBOX_SQL, {"ids": ids})
        cantidad = int(resultado.rowcount or 0)
        logger.info("[LeadRepositorySQL] Leads anonimizados: %s", cantidad)
        return cantidad

    async def marcar_convertida(self, cuando: datetime, lead_id: str | None = None, email: str | None = None) -> int:
        """Marca la consulta como convertida en trabajo: se conserva 10 años en lugar de 24 meses."""
        if lead_id is None and email is None:
            return 0
        async with self._engine.begin() as conn:
            resultado = await conn.execute(
                _MARCAR_CONVERTIDA_SQL, {"cuando": _utc_naive(cuando), "lead_id": lead_id, "email": email}
            )
        return int(resultado.rowcount or 0)

    async def mark_outbox_sent(self, outbox_id: int) -> None:
        """Actualiza el registro outbox a 'sent'."""
        async with self._engine.begin() as conn:
            await conn.execute(_MARK_OUTBOX_SENT_SQL, {"id": outbox_id})
        logger.debug("[LeadRepositorySQL] Outbox id=%s marcado como enviado", outbox_id)

    async def mark_outbox_failed(
        self,
        outbox_id: int,
        error_message: str,
        max_attempts: int = 5,
        payload: dict[str, object] | None = None,
    ) -> None:
        """Registra un intento fallido en outbox."""
        async with self._engine.begin() as conn:
            await conn.execute(
                _MARK_OUTBOX_FAILED_SQL,
                {
                    "id": outbox_id,
                    "error_message": error_message[:1000],
                    "max_attempts": max_attempts,
                    "payload": None if payload is None else serializar_aviso(payload),
                },
            )
        logger.warning("[LeadRepositorySQL] Outbox id=%s falló: %s", outbox_id, error_message)

    async def get_pending_outbox(
        self, limit: int = 10, max_attempts: int = 5, min_age_s: int = 0, esperas_min: Sequence[int] = ()
    ) -> list[AvisoPendiente]:
        """Recupera registros pendientes del outbox.

        Con `min_age_s`, una fila sin intentos solo se devuelve pasada esa antigüedad: antes puede
        estar despachándola el propio request que la creó y la alerta saldría duplicada.
        """
        async with self._engine.connect() as conn:
            # La hora se toma de la base, que es la que escribe created_at (CURRENT_TIMESTAMP).
            valor: Any = (await conn.execute(text("SELECT CURRENT_TIMESTAMP"))).scalar_one()
            ahora: datetime = datetime.fromisoformat(valor) if isinstance(valor, str) else valor
            cutoff = _hora_sql(ahora - timedelta(seconds=min_age_s)) if min_age_s > 0 else None
            filtro, cortes = _filtro_de_esperas(esperas_min, ahora)
            parametros: dict[str, Any] = {"limit": limit, "max_attempts": max_attempts, "cutoff": cutoff, **cortes}
            result = await conn.execute(text(_SELECT_PENDING_OUTBOX_SQL.format(esperas=filtro)), parametros)
            rows = result.mappings().all()
            return [cast(AvisoPendiente, dict(row)) for row in rows]

    async def is_healthy(self) -> bool:
        """Verifica la conectividad y que `leads` tenga todas las columnas que usa el INSERT.

        En 2026-09 el INSERT falló durante un mes por columnas que faltaban en producción.
        Con este chequeo, /ready da 503 si una migración no se aplicó, y el deploy lo
        detecta antes de que se pierdan leads.
        """
        try:
            async with self._engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
                faltantes = await conn.run_sync(_columnas_faltantes_en_leads)
            if faltantes:
                logger.error("[LeadRepositorySQL] Faltan columnas en leads (¿migración sin aplicar?): %s", faltantes)
                return False
            return True
        except Exception as e:
            logger.warning("[LeadRepositorySQL] Health check falló: %s", e)
            return False
