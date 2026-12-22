"""src/infrastructure/persistence/repositories/asistente_repository.py — Módulo asistente DataMaq."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path

from src.domain.asistente.entities import Conversacion
from src.domain.asistente.ports import ConversacionesRepository, EstadoChatwootRepository
from src.domain.asistente.value_objects import MensajeOperador, Slots


def _conectar(ruta: Path) -> sqlite3.Connection:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(ruta), check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL;")
    return conn


class SqliteConversacionesRepository(ConversacionesRepository):
    """Persistencia SQLite de Conversaciones y mensajes no entendidos."""

    def __init__(self, ruta_db: Path) -> None:
        self._ruta = ruta_db
        self._inicializar()

    def _inicializar(self) -> None:
        with _conectar(self._ruta) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS asistente_conversaciones (
                    id TEXT PRIMARY KEY,
                    estado TEXT NOT NULL,
                    slots_json TEXT NOT NULL,
                    fallos INTEGER NOT NULL,
                    motivo_derivacion TEXT,
                    mensajes INTEGER NOT NULL,
                    actualizado_en TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS asistente_no_entendidos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    texto TEXT NOT NULL,
                    creado_en TEXT NOT NULL
                )
                """
            )

    def guardar(self, id_: str, conversacion: Conversacion, momento: datetime) -> None:
        slots_json = json.dumps(
            {
                "servicio": conversacion.slots.servicio,
                "tarifa": conversacion.slots.tarifa,
                "zona": conversacion.slots.zona,
                "contacto": conversacion.slots.contacto,
            },
            ensure_ascii=False,
        )
        with _conectar(self._ruta) as conn:
            conn.execute(
                """
                INSERT INTO asistente_conversaciones
                    (id, estado, slots_json, fallos, motivo_derivacion, mensajes, actualizado_en)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    estado = excluded.estado,
                    slots_json = excluded.slots_json,
                    fallos = excluded.fallos,
                    motivo_derivacion = excluded.motivo_derivacion,
                    mensajes = excluded.mensajes,
                    actualizado_en = excluded.actualizado_en
                """,
                (
                    id_,
                    conversacion.estado,
                    slots_json,
                    conversacion.fallos,
                    conversacion.motivo_derivacion,
                    conversacion.mensajes,
                    momento.isoformat(),
                ),
            )

    def obtener(self, id_: str) -> Conversacion | None:
        with _conectar(self._ruta) as conn:
            fila = conn.execute(
                """
                SELECT estado, slots_json, fallos, motivo_derivacion, mensajes
                FROM asistente_conversaciones WHERE id = ?
                """,
                (id_,),
            ).fetchone()
        if fila is None:
            return None
        slots_raw = json.loads(str(fila[1]))
        slots = Slots(
            servicio=slots_raw.get("servicio"),
            tarifa=slots_raw.get("tarifa"),
            zona=slots_raw.get("zona"),
            contacto=slots_raw.get("contacto"),
        )
        return Conversacion(
            estado=str(fila[0]),
            slots=slots,
            fallos=int(fila[2]),
            motivo_derivacion=str(fila[3]) if fila[3] is not None else None,
            mensajes=int(fila[4]),
        )

    def registrar_no_entendido(self, texto: str, momento: datetime) -> None:
        with _conectar(self._ruta) as conn:
            conn.execute(
                "INSERT INTO asistente_no_entendidos (texto, creado_en) VALUES (?, ?)",
                (texto[:500], momento.isoformat()),
            )


class SqliteEstadoChatwootRepository(EstadoChatwootRepository):
    """Persistencia SQLite de vínculos sesión <-> Chatwoot y cola de mensajes de operador."""

    def __init__(self, ruta_db: Path) -> None:
        self._ruta = ruta_db
        self._inicializar()

    def _inicializar(self) -> None:
        with _conectar(self._ruta) as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS asistente_chatwoot_vinculos (
                    sesion_id TEXT PRIMARY KEY,
                    remota_id TEXT NOT NULL UNIQUE,
                    source_id TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS asistente_chatwoot_mensajes (
                    seq INTEGER PRIMARY KEY AUTOINCREMENT,
                    sesion_id TEXT NOT NULL,
                    id_remoto TEXT NOT NULL,
                    contenido TEXT NOT NULL,
                    creado_en TEXT NOT NULL,
                    UNIQUE(sesion_id, id_remoto)
                )
                """
            )

    def vincular(self, sesion_id: str, remota_id: str, source_id: str) -> None:
        with _conectar(self._ruta) as conn:
            conn.execute(
                """
                INSERT INTO asistente_chatwoot_vinculos (sesion_id, remota_id, source_id)
                VALUES (?, ?, ?)
                ON CONFLICT(sesion_id) DO UPDATE SET
                    remota_id = excluded.remota_id,
                    source_id = excluded.source_id
                """,
                (sesion_id, remota_id, source_id),
            )

    def remota_de(self, sesion_id: str) -> str | None:
        with _conectar(self._ruta) as conn:
            fila = conn.execute(
                "SELECT remota_id FROM asistente_chatwoot_vinculos WHERE sesion_id = ?",
                (sesion_id,),
            ).fetchone()
        return str(fila[0]) if fila is not None else None

    def source_de(self, sesion_id: str) -> str | None:
        with _conectar(self._ruta) as conn:
            fila = conn.execute(
                "SELECT source_id FROM asistente_chatwoot_vinculos WHERE sesion_id = ?",
                (sesion_id,),
            ).fetchone()
        return str(fila[0]) if fila is not None else None

    def sesion_de(self, remota_id: str) -> str | None:
        with _conectar(self._ruta) as conn:
            fila = conn.execute(
                "SELECT sesion_id FROM asistente_chatwoot_vinculos WHERE remota_id = ?",
                (remota_id,),
            ).fetchone()
        return str(fila[0]) if fila is not None else None

    def encolar(self, sesion_id: str, mensaje: MensajeOperador) -> bool:
        try:
            with _conectar(self._ruta) as conn:
                conn.execute(
                    """
                    INSERT INTO asistente_chatwoot_mensajes (sesion_id, id_remoto, contenido, creado_en)
                    VALUES (?, ?, ?, ?)
                    """,
                    (sesion_id, mensaje.id_remoto, mensaje.contenido, mensaje.creado_en),
                )
            return True
        except sqlite3.IntegrityError:
            return False

    def entrantes(self, sesion_id: str, desde: int) -> tuple[list[MensajeOperador], int]:
        with _conectar(self._ruta) as conn:
            filas = conn.execute(
                """
                SELECT id_remoto, contenido, creado_en
                FROM asistente_chatwoot_mensajes
                WHERE sesion_id = ?
                ORDER BY seq ASC
                """,
                (sesion_id,),
            ).fetchall()
        total = len(filas)
        if desde >= total:
            return ([], total)
        mensajes = [
            MensajeOperador(id_remoto=str(f[0]), contenido=str(f[1]), creado_en=str(f[2])) for f in filas[desde:]
        ]
        return (mensajes, total)
