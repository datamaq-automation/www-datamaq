"""tests/unit/test_abrir_conversaciones.py — En qué orden se anota y se crea cada conversación."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import asyncio
from dataclasses import replace

import pytest

from src.application.leads.use_cases.abrir_conversaciones import POR_PASADA, AbrirConversaciones
from src.domain.leads.entities import ConsultaParaCrm, EstadoCrm, VinculoCrm
from src.domain.leads.exceptions import CrmInciertoError, CrmNoDisponibleError, CrmRechazoError
from src.domain.leads.ports import ConsultasCrmRepository, CrmGateway

CONTACTO = VinculoCrm("3", 7)


def _consulta(numero: int) -> ConsultaParaCrm:
    return ConsultaParaCrm(
        pendiente_id=numero, intento=1, lead_id=f"consulta-{numero}", nombre="Ana", mensaje="Hola",
        email="ana@planta.com.ar", telefono=None, empresa=None, servicio=None, pagina=None, origen=None,
    )  # fmt: skip


class ConsultasEnMemoria(ConsultasCrmRepository):
    def __init__(self, pasos: list[object], cuantas: int = 1, *, sigue_siendo_mia: bool = True) -> None:
        self.pasos = pasos
        self.pendientes = [_consulta(n) for n in range(cuantas)]
        self.sigue_siendo_mia = sigue_siendo_mia

    async def tomar(self) -> ConsultaParaCrm | None:
        return self.pendientes.pop(0) if self.pendientes else None

    async def pasar_a(
        self, consulta: ConsultaParaCrm, estado: EstadoCrm, motivo: str = "", vinculo: VinculoCrm | None = None
    ) -> bool:
        self.pasos.append((estado, vinculo))
        return self.sigue_siendo_mia

    async def cerrar_vencida(self) -> tuple[str, EstadoCrm] | None:
        return None


class CrmDePrueba(CrmGateway):
    def __init__(self, pasos: list[object], falla: Exception | None = None) -> None:
        self.pasos = pasos
        self.falla = falla

    async def crear_contacto(self, consulta: ConsultaParaCrm) -> VinculoCrm:
        self.pasos.append("contacto")
        return CONTACTO

    async def crear_conversacion(self, vinculo: VinculoCrm, consulta: ConsultaParaCrm) -> VinculoCrm:
        self.pasos.append("conversación")
        if self.falla:
            raise self.falla
        return replace(vinculo, conversacion=31)


def test_anota_el_contacto_antes_de_crear_la_conversacion() -> None:
    pasos: list[object] = []
    asyncio.run(AbrirConversaciones(ConsultasEnMemoria(pasos), CrmDePrueba(pasos)).ejecutar())
    assert pasos == [
        "contacto",
        (EstadoCrm.CREANDO, CONTACTO),
        "conversación",
        (EstadoCrm.CREADA, VinculoCrm("3", 7, 31)),
    ]


def test_si_la_tomo_otro_proceso_no_crea_la_conversacion() -> None:
    pasos: list[object] = []
    consultas = ConsultasEnMemoria(pasos, sigue_siendo_mia=False)
    asyncio.run(AbrirConversaciones(consultas, CrmDePrueba(pasos)).ejecutar())
    assert "conversación" not in pasos


@pytest.mark.parametrize(
    ("falla", "estado", "quedan"),
    [
        (CrmNoDisponibleError("x"), EstadoCrm.PENDIENTE, 1),
        (CrmRechazoError("x"), EstadoCrm.FALLIDA, 0),
        (CrmInciertoError("x"), EstadoCrm.INCIERTA, 0),
    ],
)
def test_solo_corta_la_pasada_si_chatwoot_no_responde(falla: Exception, estado: EstadoCrm, quedan: int) -> None:
    pasos: list[object] = []
    consultas = ConsultasEnMemoria(pasos, cuantas=2)
    asyncio.run(AbrirConversaciones(consultas, CrmDePrueba(pasos, falla)).ejecutar())
    assert pasos[-1] == (estado, None)
    assert len(consultas.pendientes) == quedan


def test_cada_pasada_tiene_un_tope() -> None:
    pasos: list[object] = []
    consultas = ConsultasEnMemoria(pasos, cuantas=POR_PASADA + 1)
    asyncio.run(AbrirConversaciones(consultas, CrmDePrueba(pasos)).ejecutar())
    assert len(consultas.pendientes) == 1
