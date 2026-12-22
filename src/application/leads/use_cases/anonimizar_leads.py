"""src/application/leads/use_cases/anonimizar_leads.py — Conservación de consultas (decisión 2026-12-20)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from src.domain.leads.ports import LeadRepository
from src.domain.leads.services.retencion import PlazosConservacion, sumar_meses, vencio

TAMANO_LOTE = 200


@dataclass(frozen=True)
class ResultadoAnonimizacion:
    """Conteos de una corrida. Nunca lleva datos personales: se imprime y se registra tal cual."""

    candidatos: int
    anonimizados: int
    dry_run: bool


class AnonimizarLeadsUseCase:
    """Anonimiza las consultas cuyo plazo venció: 24 meses si no se convirtieron, 10 años si se convirtieron."""

    def __init__(
        self,
        repository: LeadRepository,
        plazos: PlazosConservacion | None = None,
        ahora: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._repository = repository
        self._plazos = plazos or PlazosConservacion()
        self._ahora = ahora

    async def ejecutar(self, dry_run: bool = False) -> ResultadoAnonimizacion:
        ahora = self._ahora()
        plazo_minimo = min(self._plazos.no_convertidas_meses, self._plazos.convertidas_meses)
        registros = await self._repository.listar_para_retencion(sumar_meses(ahora, -plazo_minimo))
        vencidos = [r.id for r in registros if vencio(r, ahora, self._plazos)]
        anonimizados = 0
        if not dry_run:
            for inicio in range(0, len(vencidos), TAMANO_LOTE):
                anonimizados += await self._repository.anonimizar(vencidos[inicio : inicio + TAMANO_LOTE], ahora)
        return ResultadoAnonimizacion(candidatos=len(vencidos), anonimizados=anonimizados, dry_run=dry_run)
