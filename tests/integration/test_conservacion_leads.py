"""tests/integration/test_conservacion_leads.py — Anonimización de consultas vencidas (decisión 2026-12-20).

Usa el repositorio real sobre SQLite: 24 meses si no se convirtieron, 10 años si se convirtieron;
los datos personales y los identificadores de clic se vacían y la fecha, el origen y las UTM quedan.
"""

import asyncio
import importlib
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine

from src.application.leads.use_cases.anonimizar_leads import AnonimizarLeadsUseCase
from src.domain.leads.entities import Lead
from src.domain.leads.services.retencion import sumar_meses
from src.domain.leads.value_objects import ContactInfo
from src.infrastructure.persistence.models.leads import LeadModel
from src.infrastructure.persistence.repositories import lead_repository_mysql
from src.infrastructure.persistence.repositories.lead_repository_mysql import LeadRepositorySQL
from src.infrastructure.settings.config import config

AHORA = datetime(2026, 12, 20, 12, 0)
LIMITE = sumar_meses(AHORA, -24)

# Qué pasa con cada columna al anonimizar. Una columna nueva sin clasificar rompe el test: obliga a decidir
# si es un dato personal o un identificador (por ejemplo, una IP) antes de que se acumule sin plazo.
BORRADAS = {
    "first_name", "last_name", "email", "phone", "company", "gclid", "gbraid", "wbraid", "fbclid",
    "page_location", "raw_referrer", "user_agent", "captcha_token", "rejection_reason",
}  # fmt: skip
REEMPLAZADAS = {"name", "comment"}
CONSERVADAS = {
    "id", "preferred_contact_channel", "traffic_source", "geographic_location", "created_at", "utm_source",
    "utm_medium", "utm_campaign", "lead_source", "landing_slug", "cta_element", "distribuidora", "potencia_kw",
    "servicio_interes", "utm_term", "utm_content", "status", "contacted_at", "quoted_at", "closed_at",
    "converted_at", "anonymized_at",
}  # fmt: skip


@pytest.fixture(autouse=True)
def _base(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "DATABASE_URL", f"sqlite+aiosqlite:///{tmp_path / 'conservacion.db'}")
    monkeypatch.setattr(lead_repository_mysql, "_engine", None)


def _lead(creado: datetime, **extra: Any) -> Lead:
    return Lead.create(
        contact=ContactInfo(
            name="Ing. Ana Pérez", email="ana@planta.com.ar", phone="+54 11 5555 0000", company="Planta SA"
        ),
        comment="Necesito reducir la potencia contratada.",
        created_at=creado,
        gclid="gclid-1",
        gbraid="gbraid-1",
        wbraid="wbraid-1",
        fbclid="fbclid-1",
        utm_source="google",
        utm_medium="cpc",
        utm_campaign="sem-potencia",
        lead_source="landing",
        servicio_interes="control_demanda",
        geographic_location="Garín",
        page_location="https://datamaq.com.ar/landing/x?gclid=gclid-1",
        user_agent="Mozilla/5.0",
        **extra,
    )


async def _guardar(repo: LeadRepositorySQL, lead: Lead) -> str:
    await repo.save_with_outbox(lead, {"name": "Ana Pérez", "email": "ana@planta.com.ar"})
    return str(lead.id)


async def _fila(repo: LeadRepositorySQL, lead_id: str) -> dict[str, Any]:
    async with repo._engine.connect() as conn:  # type: ignore[reportPrivateUsage]
        return dict((await conn.execute(text("SELECT * FROM leads WHERE id = :i"), {"i": lead_id})).mappings().one())


async def _payloads(repo: LeadRepositorySQL, lead_id: str) -> list[str]:
    async with repo._engine.connect() as conn:  # type: ignore[reportPrivateUsage]
        filas = await conn.execute(
            text("SELECT payload FROM lead_notifications_outbox WHERE lead_id = :i"), {"i": lead_id}
        )
        return [str(f[0]) for f in filas]


def _caso(repo: LeadRepositorySQL) -> AnonimizarLeadsUseCase:
    return AnonimizarLeadsUseCase(repository=repo, ahora=lambda: AHORA)


def test_toda_columna_de_leads_tiene_un_destino_definido() -> None:
    columnas = {c.name for c in LeadModel.__table__.columns}
    assert columnas == BORRADAS | REEMPLAZADAS | CONSERVADAS


@pytest.mark.asyncio  # type: ignore
async def test_borde_de_24_meses_menos_y_mas_un_dia() -> None:
    repo = LeadRepositorySQL()
    justo_antes = await _guardar(repo, _lead(LIMITE + timedelta(days=1)))
    justo_despues = await _guardar(repo, _lead(LIMITE - timedelta(days=1)))

    resultado = await _caso(repo).ejecutar()

    assert (resultado.candidatos, resultado.anonimizados) == (1, 1)
    assert (await _fila(repo, justo_antes))["anonymized_at"] is None
    assert (await _fila(repo, justo_despues))["anonymized_at"] is not None


@pytest.mark.asyncio  # type: ignore
async def test_vacia_datos_personales_e_identificadores_y_conserva_las_estadisticas() -> None:
    repo = LeadRepositorySQL()
    lead_id = await _guardar(repo, _lead(LIMITE - timedelta(days=1)))

    await _caso(repo).ejecutar()
    fila = await _fila(repo, lead_id)

    for columna in BORRADAS:
        assert fila[columna] is None, columna
    assert fila["name"] == fila["comment"] == "[anonimizado]"
    assert fila["utm_source"] == "google"
    assert fila["utm_medium"] == "cpc"
    assert fila["utm_campaign"] == "sem-potencia"
    assert fila["lead_source"] == "landing"
    assert fila["servicio_interes"] == "control_demanda"
    assert fila["geographic_location"] == "Garín"
    assert str(fila["created_at"]).startswith(str((LIMITE - timedelta(days=1)).date()))
    assert fila["anonymized_at"] is not None


@pytest.mark.asyncio  # type: ignore
async def test_tambien_limpia_los_datos_repetidos_en_el_outbox() -> None:
    repo = LeadRepositorySQL()
    lead_id = await _guardar(repo, _lead(LIMITE - timedelta(days=1)))
    assert "ana@planta.com.ar" in (await _payloads(repo, lead_id))[0]

    await _caso(repo).ejecutar()

    assert [json.loads(p) for p in await _payloads(repo, lead_id)] == [{}]


@pytest.mark.asyncio  # type: ignore
async def test_una_consulta_convertida_nunca_se_toca_a_los_24_meses() -> None:
    repo = LeadRepositorySQL()
    convertida = await _guardar(repo, _lead(sumar_meses(AHORA, -36)))
    assert await repo.marcar_convertida(sumar_meses(AHORA, -35), lead_id=convertida) == 1

    resultado = await _caso(repo).ejecutar()

    assert resultado.candidatos == 0
    fila = await _fila(repo, convertida)
    assert fila["email"] == "ana@planta.com.ar"
    assert fila["gclid"] == "gclid-1"
    assert fila["anonymized_at"] is None


@pytest.mark.asyncio  # type: ignore
async def test_la_convertida_se_anonimiza_pasados_10_anios() -> None:
    repo = LeadRepositorySQL()
    limite = sumar_meses(AHORA, -120)
    vigente = await _guardar(repo, _lead(limite - timedelta(days=30)))
    vencida = await _guardar(repo, _lead(limite - timedelta(days=30)))
    await repo.marcar_convertida(limite + timedelta(days=1), lead_id=vigente)
    await repo.marcar_convertida(limite - timedelta(days=1), lead_id=vencida)

    await _caso(repo).ejecutar()

    assert (await _fila(repo, vigente))["anonymized_at"] is None
    assert (await _fila(repo, vencida))["anonymized_at"] is not None


@pytest.mark.asyncio  # type: ignore
async def test_un_contacto_reciente_reinicia_el_plazo() -> None:
    repo = LeadRepositorySQL()
    lead_id = await _guardar(repo, _lead(sumar_meses(AHORA, -30), contacted_at=AHORA - timedelta(days=5)))

    assert (await _caso(repo).ejecutar()).candidatos == 0
    assert (await _fila(repo, lead_id))["anonymized_at"] is None


@pytest.mark.asyncio  # type: ignore
async def test_dry_run_solo_cuenta_y_la_corrida_es_idempotente() -> None:
    repo = LeadRepositorySQL()
    lead_id = await _guardar(repo, _lead(LIMITE - timedelta(days=1)))

    seco = await _caso(repo).ejecutar(dry_run=True)
    assert (seco.candidatos, seco.anonimizados, seco.dry_run) == (1, 0, True)
    assert (await _fila(repo, lead_id))["email"] == "ana@planta.com.ar"

    primera = await _caso(repo).ejecutar()
    segunda = await _caso(repo).ejecutar()
    assert primera.anonimizados == 1
    assert (segunda.candidatos, segunda.anonimizados) == (0, 0)


@pytest.mark.asyncio  # type: ignore
async def test_marcar_convertida_por_correo_y_no_marca_una_ya_anonimizada() -> None:
    repo = LeadRepositorySQL()
    reciente = await _guardar(repo, _lead(AHORA - timedelta(days=3)))
    assert await repo.marcar_convertida(AHORA, email="ana@planta.com.ar") == 1
    assert (await _fila(repo, reciente))["converted_at"] is not None

    vencida = await _guardar(repo, _lead(LIMITE - timedelta(days=1)))
    await _caso(repo).ejecutar()
    assert await repo.marcar_convertida(AHORA, lead_id=vencida) == 0
    assert await repo.marcar_convertida(AHORA) == 0


@pytest.mark.asyncio  # type: ignore
async def test_los_comandos_cuentan_y_anonimizan_sin_imprimir_datos_personales(tmp_path: Path) -> None:
    import os
    import subprocess
    import sys

    repo = LeadRepositorySQL()
    vencida = await _guardar(repo, _lead(LIMITE - timedelta(days=1)))
    raiz = Path(__file__).resolve().parent.parent.parent
    entorno = {**os.environ, "DATABASE_URL": str(config.DATABASE_URL)}

    def correr(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(  # noqa: S603  # intérprete propio y módulos del repo
            [sys.executable, *args], cwd=raiz, env=entorno, capture_output=True, text=True, timeout=60, check=False
        )

    seco = correr("-m", "src.infrastructure.cli.anonimizar_leads", "--dry-run")
    assert "candidatos=1 anonimizados=0" in seco.stdout + seco.stderr
    assert (await _fila(repo, vencida))["email"] == "ana@planta.com.ar"

    real = correr("-m", "src.infrastructure.cli.anonimizar_leads")
    assert "candidatos=1 anonimizados=1" in real.stdout + real.stderr
    assert "planta.com.ar" not in real.stdout + real.stderr
    assert (await _fila(repo, vencida))["email"] is None

    reciente = await _guardar(repo, _lead(AHORA - timedelta(days=2)))
    marcada = correr("-m", "src.infrastructure.cli.marcar_convertida", "--id", reciente)
    assert marcada.returncode == 0 and "consultas marcadas=1" in marcada.stdout + marcada.stderr, marcada.stderr
    assert correr("-m", "src.infrastructure.cli.marcar_convertida", "--id", "no-existe").returncode == 1


def test_marcar_convertida_exige_id_o_correo() -> None:
    from src.infrastructure.cli.marcar_convertida import main

    with pytest.raises(SystemExit) as salida:
        main([])
    assert salida.value.code == 2


def test_anonimizar_leads_rechaza_opciones_desconocidas() -> None:
    from src.infrastructure.cli.anonimizar_leads import main

    with pytest.raises(SystemExit) as salida:
        main(["--borrar-todo"])
    assert salida.value.code == 2


@pytest.mark.parametrize(
    ("modulo", "argumentos"),
    [("anonimizar_leads", ["--dry-run"]), ("marcar_convertida", ["--id", "no-existe"])],
)
def test_los_comandos_cierran_el_pool_antes_de_cerrar_el_loop(
    modulo: str, argumentos: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    cerrados: list[bool] = []
    original = AsyncEngine.dispose

    async def dispose(self: AsyncEngine, close: bool = True) -> None:
        cerrados.append(asyncio.get_running_loop().is_running())
        await original(self, close)

    monkeypatch.setattr(AsyncEngine, "dispose", dispose)

    asyncio.run(_guardar(LeadRepositorySQL(), _lead(AHORA)))  # crea las tablas

    importlib.import_module(f"src.infrastructure.cli.{modulo}").main(argumentos)

    assert cerrados == [True]
    assert lead_repository_mysql._engine is None  # type: ignore[reportPrivateUsage]


def test_completar_por_clave_actualiza_solo_el_lead_de_esa_clave() -> None:
    async def escenario() -> tuple[int, int, dict[str, Any]]:
        repo = LeadRepositorySQL()
        parcial, otro = _lead(AHORA), _lead(AHORA)
        await repo.save_with_outbox(parcial, {}, submission_key="chatwoot-7")
        await repo.save_with_outbox(otro, {}, submission_key="chatwoot-8")
        completo = Lead.create(contact=ContactInfo(name="Juan", company="Frío Sur"), comment="No enfría")
        tocados = await repo.completar_por_clave("chatwoot-7", completo)
        ninguno = await repo.completar_por_clave("chatwoot-99", completo)
        assert (await _fila(repo, str(otro.id)))["comment"] != "No enfría"
        return tocados, ninguno, await _fila(repo, str(parcial.id))

    tocados, ninguno, fila = asyncio.run(escenario())
    assert (tocados, ninguno) == (1, 0)
    assert (fila["name"], fila["company"], fila["comment"]) == ("Juan", "Frío Sur", "No enfría")
    assert fila["email"] == "ana@planta.com.ar"  # el contacto no se pisa
