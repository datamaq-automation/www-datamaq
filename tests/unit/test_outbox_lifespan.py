"""tests/unit/test_outbox_lifespan.py — Pruebas para el ciclo de vida del Outbox Worker en FastAPI."""

import asyncio
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import FastAPI

from src.infrastructure.fastapi.app import _outbox_worker_loop, lifespan
from src.infrastructure.settings.config import config


@pytest.mark.asyncio
async def test_lifespan_inicia_y_cancela_worker_ordenadamente(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "OUTBOX_WORKER_ENABLED", True)
    monkeypatch.setattr(config, "OUTBOX_WORKER_INTERVAL_S", 1)

    app = FastAPI()

    # Monitorear la creación de la tarea en el lifespan
    async with lifespan(app):
        # Tarea debe estar corriendo
        tasks = [t for t in asyncio.all_tasks() if t.get_name() == "outbox_worker_loop"]
        assert len(tasks) == 1
        assert not tasks[0].done()

    # Al salir del bloque async with, la tarea debe haber terminado/cancelado
    tasks_post = [t for t in asyncio.all_tasks() if t.get_name() == "outbox_worker_loop"]
    assert len(tasks_post) == 0 or tasks_post[0].done()


@pytest.mark.asyncio
async def test_lifespan_respeta_flag_deshabilitado(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "OUTBOX_WORKER_ENABLED", False)

    app = FastAPI()

    async with lifespan(app):
        tasks = [t for t in asyncio.all_tasks() if t.get_name() == "outbox_worker_loop"]
        assert len(tasks) == 0


@pytest.mark.asyncio
async def test_outbox_worker_loop_ejecuta_ciclo_y_cancela_gracefully(monkeypatch: pytest.MonkeyPatch) -> None:
    mock_processor = AsyncMock()
    mock_processor.process_pending.return_value = {"processed": 2, "sent": 2, "failed": 0}

    monkeypatch.setattr(config, "OUTBOX_WORKER_INTERVAL_S", 0.01)

    with patch("src.infrastructure.fastapi.dependencies.get_outbox_processor", return_value=mock_processor):
        task = asyncio.create_task(_outbox_worker_loop())
        # Permitir que el loop ejecute al menos una iteración
        await asyncio.sleep(0.03)
        task.cancel()
        await task

    assert task.done()
    assert mock_processor.process_pending.called


@pytest.mark.asyncio
async def test_al_arrancar_queda_registrado_el_entorno(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "OUTBOX_WORKER_ENABLED", False)
    with patch("src.infrastructure.fastapi.app.logger.info") as registrar:
        async with lifespan(FastAPI()):
            pass
    registrar.assert_any_call("[Config] Entorno: %s", "test")
