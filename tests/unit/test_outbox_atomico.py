"""tests/unit/test_outbox_atomico.py — save_with_outbox es atómico (ISO 9001 §8.2.3).

Usa un motor doble: cada transacción acumula sus escrituras y solo las confirma en COMMIT.
Si el COMMIT falla o un INSERT falla, las escrituras pendientes se descartan (ROLLBACK).
Así se verifica que un fallo nunca deja un lead sin su fila de outbox, ni al revés.
"""

import json
from typing import Any

import pytest

from src.application.leads.notification_gateway import NotificationGateway
from src.application.leads.use_cases.submit_lead import SubmitLeadInput, SubmitLeadUseCase
from src.domain.leads.entities import Lead
from src.domain.leads.value_objects import ContactInfo
from src.infrastructure.persistence.mysql import lead_repository_mysql as repo_mod
from src.infrastructure.persistence.mysql.lead_repository_mysql import (
    _INSERT_OUTBOX_SQL,
    _INSERT_SQL,
    LeadRepositorySQL,
)

TABLA_LEADS = "leads"
TABLA_OUTBOX = "lead_notifications_outbox"


class _Resultado:
    def __init__(self, lastrowid: int | None) -> None:
        self.lastrowid = lastrowid


class _Conexion:
    """Conexión doble: registra escrituras pendientes de la transacción actual."""

    def __init__(self, motor: "_MotorDoble") -> None:
        self._motor = motor
        self.pendientes: list[tuple[str, dict[str, Any]]] = []

    async def run_sync(self, fn: Any, *args: Any) -> None:
        # create_all: DDL, no escribe filas de datos.
        return None

    async def execute(self, sentencia: Any, parametros: dict[str, Any] | None = None) -> _Resultado:
        if sentencia is _INSERT_SQL:
            self.pendientes.append((TABLA_LEADS, dict(parametros or {})))
            return _Resultado(lastrowid=None)
        if sentencia is _INSERT_OUTBOX_SQL:
            if self._motor.falla_en_insert_outbox:
                raise RuntimeError("INSERT en outbox rechazado")
            self._motor.ultimo_id_outbox += 1
            self.pendientes.append((TABLA_OUTBOX, dict(parametros or {})))
            return _Resultado(lastrowid=self._motor.ultimo_id_outbox)
        raise AssertionError("sentencia inesperada en el doble")


class _Transaccion:
    def __init__(self, motor: "_MotorDoble") -> None:
        self._motor = motor
        self._conexion = _Conexion(motor)

    async def __aenter__(self) -> _Conexion:
        return self._conexion

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> bool:
        if exc_type is None:
            hay_escrituras = bool(self._conexion.pendientes)
            if hay_escrituras and self._motor.falla_en_commit:
                # COMMIT rechazado: nada de lo pendiente llega a las tablas.
                self._conexion.pendientes.clear()
                raise RuntimeError("COMMIT rechazado")
            self._motor.confirmadas.extend(self._conexion.pendientes)
        # Con excepción: ROLLBACK, se descartan los pendientes y la excepción se propaga.
        self._conexion.pendientes.clear()
        return False


class _MotorDoble:
    def __init__(self, falla_en_commit: bool = False, falla_en_insert_outbox: bool = False) -> None:
        self.falla_en_commit = falla_en_commit
        self.falla_en_insert_outbox = falla_en_insert_outbox
        self.confirmadas: list[tuple[str, dict[str, Any]]] = []
        self.ultimo_id_outbox = 0

    def begin(self) -> _Transaccion:
        return _Transaccion(self)

    def filas(self, tabla: str) -> int:
        return sum(1 for nombre, _ in self.confirmadas if nombre == tabla)


class _NotificadorOk(NotificationGateway):
    def __init__(self) -> None:
        self.llamadas = 0

    async def notify_lead(self, lead_data: dict[str, Any]) -> dict[str, Any]:
        self.llamadas += 1
        return {"status": "sent", "channel": "telegram"}


def _lead() -> Lead:
    contacto = ContactInfo(name="Ing. Prueba", email="prueba@example.com", phone="1155550000", company="Planta SA")
    return Lead.create(contact=contacto, comment="Quiero una consulta de factura")


def _payload(lead: Lead) -> dict[str, Any]:
    return {"lead_id": str(lead.id), "name": lead.contact.name, "comment": lead.comment}


def _repo_con(monkeypatch: pytest.MonkeyPatch, motor: _MotorDoble) -> LeadRepositorySQL:
    monkeypatch.setattr(repo_mod, "_get_engine", lambda: motor)
    return LeadRepositorySQL()


@pytest.mark.asyncio
async def test_fallo_del_commit_no_deja_lead_ni_outbox(monkeypatch: pytest.MonkeyPatch) -> None:
    motor = _MotorDoble(falla_en_commit=True)
    repo = _repo_con(monkeypatch, motor)
    lead = _lead()

    with pytest.raises(RuntimeError, match="COMMIT rechazado"):
        await repo.save_with_outbox(lead, _payload(lead), channel="telegram")

    assert motor.filas(TABLA_LEADS) == 0
    assert motor.filas(TABLA_OUTBOX) == 0


@pytest.mark.asyncio
async def test_fallo_del_insert_outbox_revierte_tambien_el_lead(monkeypatch: pytest.MonkeyPatch) -> None:
    motor = _MotorDoble(falla_en_insert_outbox=True)
    repo = _repo_con(monkeypatch, motor)
    lead = _lead()

    with pytest.raises(RuntimeError, match="INSERT en outbox rechazado"):
        await repo.save_with_outbox(lead, _payload(lead), channel="telegram")

    assert motor.filas(TABLA_LEADS) == 0
    assert motor.filas(TABLA_OUTBOX) == 0


@pytest.mark.asyncio
async def test_exito_deja_lead_y_outbox_confirmados(monkeypatch: pytest.MonkeyPatch) -> None:
    motor = _MotorDoble()
    repo = _repo_con(monkeypatch, motor)
    lead = _lead()

    outbox_id = await repo.save_with_outbox(lead, _payload(lead), channel="telegram")

    assert outbox_id == 1
    assert motor.filas(TABLA_LEADS) == 1
    assert motor.filas(TABLA_OUTBOX) == 1
    fila_outbox = next(params for nombre, params in motor.confirmadas if nombre == TABLA_OUTBOX)
    assert fila_outbox["channel"] == "telegram"
    assert json.loads(fila_outbox["payload"])["lead_id"] == str(lead.id)


@pytest.mark.asyncio
async def test_caso_de_uso_con_fallo_de_commit_devuelve_reintento_y_no_success(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    motor = _MotorDoble(falla_en_commit=True)
    repo = _repo_con(monkeypatch, motor)
    notificador = _NotificadorOk()
    caso = SubmitLeadUseCase(repository=repo, notification_gateway=notificador)

    resultado = await caso.execute(
        SubmitLeadInput(name="Ana Prueba", comment="Quiero una consulta de factura", email="ana@example.com")
    )

    assert resultado.status == "retry_required"
    assert resultado.status != "success"
    assert resultado.errors == ["persistencia_fallida"]
    assert motor.filas(TABLA_LEADS) == 0
    assert motor.filas(TABLA_OUTBOX) == 0
    # El equipo igual recibe la notificación (incidente 2026-10-09).
    assert notificador.llamadas == 1
