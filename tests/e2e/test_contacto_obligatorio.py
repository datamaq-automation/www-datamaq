"""tests/e2e/test_contacto_obligatorio.py — No se acepta una consulta que no se puede responder (#277)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from typing import Any
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from src.domain.leads.value_objects import LeadSubmissionResult, tiene_medio_de_contacto
from src.infrastructure.fastapi.app import app
from src.infrastructure.fastapi.routers import contact_routes

BASE: dict[str, Any] = {"name": "Persona de prueba", "comment": "Consulta de prueba"}


@pytest.fixture
def enviar(monkeypatch: pytest.MonkeyPatch) -> Any:
    """Cliente con el caso de uso simulado: `recibidos` tiene lo que pasó la validación."""
    recibidos: list[Any] = []

    class _CasoDeUso:
        async def execute(self, entrada: Any) -> LeadSubmissionResult:
            recibidos.append(entrada)
            return LeadSubmissionResult(status="success", lead_id="lead_1")

    monkeypatch.setattr(contact_routes, "crear_submit_lead", lambda *_, **__: _CasoDeUso())
    monkeypatch.setattr(contact_routes, "verificar_token", AsyncMock(return_value=True))
    cliente = TestClient(app, base_url="https://datamaq.com.ar")

    def _enviar(**datos: Any) -> tuple[int, int]:
        antes = len(recibidos)
        codigo = cliente.post("/api/v1/contact", json=BASE | datos).status_code
        return codigo, len(recibidos) - antes

    return _enviar


@pytest.mark.parametrize(
    "datos", [{}, {"email": None, "phone": None}, {"phone": ""}, {"phone": "   "}, {"phone": "no tengo"}]
)
def test_sin_medio_de_contacto_responde_422_y_no_registra(enviar: Any, datos: dict[str, Any]) -> None:
    assert enviar(**datos) == (422, 0)


@pytest.mark.parametrize("datos", [{"email": "persona@example.com"}, {"phone": "11 5555-0000"}])
def test_con_un_solo_medio_alcanza(enviar: Any, datos: dict[str, Any]) -> None:
    assert enviar(**datos) == (201, 1)


def test_el_descarte_del_chatbot_se_sigue_registrando(enviar: Any) -> None:
    """Es una estadística de lo que no se toma: no espera respuesta, así que no lleva contacto."""
    assert enviar(phone="", qualificationStatus="descartado", rejectionReason="fuera_de_zona") == (201, 1)


def test_el_senuelo_sigue_respondiendo_exito_sin_registrar(enviar: Any) -> None:
    """Un 422 le diría al bot qué campo completar."""
    assert enviar(website_url_hp="http://spam.example") == (201, 0)


@pytest.mark.parametrize(
    ("email", "telefono", "esperado"),
    [("a@b.co", None, True), (None, "+54 9 11 5555-0000", True), (None, "12345", False), (" ", " ", False)],
)
def test_tiene_medio_de_contacto(email: str | None, telefono: str | None, esperado: bool) -> None:
    assert tiene_medio_de_contacto(email, telefono) is esperado
