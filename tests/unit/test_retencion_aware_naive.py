"""tests/unit/test_retencion_aware_naive.py — Compatibilidad entre fechas naive de BD y datetime.now(timezone.utc)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from datetime import UTC, datetime

from src.domain.leads.services.retencion import PlazosConservacion, RegistroRetencion, vencio


def test_vencio_compara_fechas_naive_de_bd_con_ahora_utc_aware() -> None:
    registro = RegistroRetencion(
        id="lead-1",
        created_at=datetime(2024, 1, 1, 12, 0, 0),
        contacted_at=datetime(2024, 2, 1, 12, 0, 0),
    )
    ahora_aware = datetime(2026, 3, 1, 12, 0, 0, tzinfo=UTC)
    assert vencio(registro, ahora_aware, PlazosConservacion()) is True

    ahora_antes = datetime(2026, 1, 15, 12, 0, 0, tzinfo=UTC)
    assert vencio(registro, ahora_antes, PlazosConservacion()) is False
