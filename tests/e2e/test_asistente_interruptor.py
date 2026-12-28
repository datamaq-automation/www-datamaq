"""tests/e2e/test_asistente_interruptor.py — «Asistente IA» apagado por defecto con ASISTENTE_HABILITADO (#275)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import subprocess
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.infrastructure.fastapi.app import app, registrar_asistente
from src.infrastructure.plantillas.generador import generar_sitio_publico
from src.infrastructure.settings.config import config


def _html(destino: Path) -> list[str]:
    generar_sitio_publico(public_dir=destino)
    paginas = [f.read_text(encoding="utf-8") for f in destino.rglob("*.html")]
    assert len(paginas) > 10
    return paginas


def test_apagado_no_hay_boton_ni_css(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(config, "ASISTENTE_HABILITADO", False)
    for html in _html(tmp_path):
        assert "c-asistente-fab" not in html
        assert "css/asistente.css" not in html


def test_encendido_aparece_en_las_paginas(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(config, "ASISTENTE_HABILITADO", True)
    for html in _html(tmp_path):
        assert ('data-component="asistente-fab"' in html) == ("css/asistente.css" in html)
    assert 'data-component="asistente-fab"' in (tmp_path / "index.html").read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("metodo", "ruta"), [("POST", "conversaciones"), ("GET", "metricas"), ("POST", "conversaciones/x/mensajes")]
)
def test_apagado_la_api_responde_404(metodo: str, ruta: str) -> None:
    with TestClient(app, base_url="https://datamaq.com.ar") as cliente:
        assert cliente.request(metodo, f"/api/asistente/{ruta}").status_code == 404


def test_encendido_la_api_se_registra(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "ASISTENTE_HABILITADO", True)
    aplicacion = FastAPI()
    registrar_asistente(aplicacion)
    assert TestClient(aplicacion).get("/api/asistente/metricas").status_code == 200


def test_apagado_por_defecto_y_sin_crear_su_base() -> None:
    """Proceso aparte: la app ya está importada en este y no diría nada del arranque."""
    codigo = (
        "import sys; import src.infrastructure.fastapi.app; from src.infrastructure.settings.config import config;"
        "assert config.ASISTENTE_HABILITADO is False;"
        "assert 'src.infrastructure.composicion.asistente' not in sys.modules"
    )
    entorno = {
        "PATH": "/usr/bin:/bin",
        "ENVIRONMENT": "test",
        "DATABASE_URL": "sqlite+aiosqlite:///:memory:",
        "ASISTENTE_HABILITADO": "",
    }
    proceso = subprocess.run([sys.executable, "-c", codigo], env=entorno, capture_output=True, text=True, check=False)
    assert proceso.returncode == 0, proceso.stderr
