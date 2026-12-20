"""tests/e2e/test_localidad_por_landing.py — La localidad del lead depende de la landing (#261).

Las líneas de energía (factor de potencia y control de demanda) declaran «CABA y GBA». El resto de
las landings del formulario único sigue con «Zona Norte GBA» (valor por defecto de la macro). La
localidad viaja en `data-localidad` → FormManager → `geographicLocation` → lead.geographic_location.
"""

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient

from src.application.leads.notification_gateway import NotificationGateway
from src.application.leads.use_cases.submit_lead import SubmitLeadInput, SubmitLeadUseCase
from src.domain.leads.entities import Lead
from src.domain.leads.repositories import LeadRepository
from src.infrastructure.fastapi.app import app

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
FORM_JS = REPO_ROOT / "static/js/modules/FormManager.js"
CLAVE = "3f2b8c1e-4d5a-4b6c-8d7e-9f0a1b2c3d4e"


async def _html(ruta: str) -> str:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as client:
        response = await client.get(ruta)
    assert response.status_code == 200, ruta
    return response.text


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("ruta", ["/landing/factor-potencia", "/landing/control-demanda"])  # type: ignore
async def test_landings_de_energia_declaran_caba_y_gba(ruta: str) -> None:
    html = await _html(ruta)
    assert 'data-localidad="CABA y GBA"' in html
    assert 'data-localidad="Zona Norte GBA"' not in html


@pytest.mark.asyncio  # type: ignore
async def test_landing_del_resto_sigue_con_zona_norte_por_defecto() -> None:
    html = await _html("/landing/electronica-industrial-grafica-papelera")
    assert 'data-localidad="Zona Norte GBA"' in html
    assert 'data-localidad="CABA y GBA"' not in html


def _geografia_enviada(dataset: dict[str, str]) -> str | None:
    """Ejecuta FormManager.collectData en Node con un formulario sin selector de zona."""
    script = (
        "import fs from 'node:fs';\n"
        f"const code = fs.readFileSync({json.dumps(str(FORM_JS))}, 'utf8').replace(/^import .*$/gm, '');\n"
        "const stubs = 'const getAttributionSource = () => \"\"; const captureAndPersistCampaign = () => null;'\n"
        "  + 'const logError = () => {}; const logInfo = () => {};';\n"
        "const m = await import('data:text/javascript;base64,' + Buffer.from(stubs + code).toString('base64'));\n"
        "globalThis.window = { location: { href: 'https://datamaq.com.ar/' } };\n"
        "globalThis.document = { querySelector: () => null };\n"
        "globalThis.HTMLInputElement = class {}; globalThis.HTMLTextAreaElement = class {};\n"
        f"const yo = {{ form: {{ dataset: {json.dumps(dataset)}, querySelector: () => null }},"
        " submissionKey: 'k' };\n"
        "const datos = m.FormManager.prototype.collectData.call(yo);\n"
        "process.stdout.write(JSON.stringify(datos.geographicLocation));\n"
    )
    res = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    zona: str | None = json.loads(res.stdout)
    return zona


@pytest.mark.parametrize("localidad", ["CABA y GBA", "Zona Norte GBA"])  # type: ignore
def test_formmanager_envia_la_localidad_del_formulario(localidad: str) -> None:
    assert _geografia_enviada({"localidad": localidad}) == localidad


class RepositorioEnMemoria(LeadRepository):
    def __init__(self) -> None:
        self.leads: list[Lead] = []

    async def save(self, lead: Lead) -> None:
        self.leads.append(lead)

    async def save_with_outbox(
        self,
        lead: Lead,
        notification_payload: dict[str, Any],
        channel: str = "telegram",
        submission_key: str | None = None,
    ) -> int | None:
        self.leads.append(lead)
        return len(self.leads)

    async def mark_outbox_sent(self, outbox_id: int) -> None:
        return None

    async def mark_outbox_failed(self, outbox_id: int, error_message: str, max_attempts: int = 5) -> None:
        return None

    async def find_recent_contacts(self, since: Any) -> list[tuple[str, str | None, str | None]]:
        return []

    async def purge_submission_keys(self, older_than: Any) -> int:
        return 0


class NotificadorDoble(NotificationGateway):
    async def notify_lead(self, lead_data: dict[str, Any]) -> dict[str, Any]:
        return {"status": "sent", "channel": "telegram"}


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("localidad", ["CABA y GBA", "Zona Norte GBA"])  # type: ignore
async def test_el_lead_guarda_la_localidad_recibida(localidad: str) -> None:
    repo = RepositorioEnMemoria()
    caso = SubmitLeadUseCase(repository=repo, notification_gateway=NotificadorDoble())

    resultado = await caso.execute(
        SubmitLeadInput(
            name="Ana Prueba",
            comment="Quiero revisar mi potencia contratada",
            email="ana@example.com",
            phone="11 5555-0000",
            submission_key=CLAVE,
            geographic_location=localidad,
        )
    )

    assert resultado.status == "success"
    assert len(repo.leads) == 1
    assert repo.leads[0].geographic_location == localidad
