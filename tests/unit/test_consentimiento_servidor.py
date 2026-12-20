"""tests/unit/test_consentimiento_servidor.py — La decisión de cookies llega hasta el envío a GA4 del servidor.

El formulario manda `cookieConsent`; la ruta y el caso de uso la pasan a las notificaciones
(incluido el outbox, para que un reintento respete la misma decisión).
"""

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from src.application.leads.lead_dto import ContactSubmitPayload
from src.application.leads.use_cases.submit_lead import SubmitLeadUseCase
from src.infrastructure.fastapi.routers.contact_routes import _build_lead_input  # type: ignore

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
FORM_JS = REPO_ROOT / "static/js/modules/FormManager.js"


class _Repositorio:
    def __init__(self) -> None:
        self.outbox: dict[str, Any] = {}

    async def find_recent_contacts(self, desde: Any) -> list[Any]:
        return []

    async def save_with_outbox(self, lead: Any, payload: dict[str, Any], **_: Any) -> int:
        self.outbox = dict(payload)
        return 1

    async def mark_outbox_sent(self, outbox_id: int) -> None: ...


class _Gateway:
    def __init__(self) -> None:
        self.recibido: dict[str, Any] = {}

    async def notify_lead(self, lead_data: dict[str, Any]) -> dict[str, Any]:
        self.recibido = dict(lead_data)
        return {"status": "sent"}


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("consentimiento", ["accepted", "rejected", "pending", None])  # type: ignore
async def test_la_decision_llega_a_la_notificacion_y_al_outbox(consentimiento: str | None) -> None:
    payload = ContactSubmitPayload(
        name="Persona de Prueba", comment="Consulta", email="prueba@example.com", cookieConsent=consentimiento
    )
    repo, gateway = _Repositorio(), _Gateway()
    await SubmitLeadUseCase(repository=repo, notification_gateway=gateway).execute(  # type: ignore
        _build_lead_input(payload, "req-1")
    )
    assert gateway.recibido["cookie_consent"] == consentimiento
    assert repo.outbox["cookie_consent"] == consentimiento


@pytest.mark.parametrize(  # type: ignore
    ("almacen", "esperado"),
    [
        ("{ getItem: () => 'accepted' }", "accepted"),
        ("{ getItem: () => 'rejected' }", "rejected"),
        ("{ getItem: () => null }", "pending"),
        ("{ getItem: () => { throw new Error('bloqueado'); } }", "pending"),
    ],
)
def test_el_formulario_manda_la_decision_guardada(almacen: str, esperado: str) -> None:
    script = (
        "import fs from 'node:fs';\n"
        f"const code = fs.readFileSync({json.dumps(str(FORM_JS))}, 'utf8').replace(/^import .*$/gm, '');\n"
        "const stubs = 'const getAttributionSource = () => \"\"; const captureAndPersistCampaign = () => null;'\n"
        "  + 'const logError = () => {}; const logInfo = () => {};';\n"
        "const m = await import('data:text/javascript;base64,' + Buffer.from(stubs + code).toString('base64'));\n"
        f"globalThis.localStorage = {almacen};\n"
        "globalThis.window = { location: { href: 'https://datamaq.com.ar/' } };\n"
        "globalThis.document = { querySelector: () => null };\n"
        "globalThis.HTMLInputElement = class {}; globalThis.HTMLTextAreaElement = class {};\n"
        "const yo = { form: { dataset: {}, querySelector: () => null }, submissionKey: 'k' };\n"
        "process.stdout.write(JSON.stringify(m.FormManager.prototype.collectData.call(yo).cookieConsent));\n"
    )
    res = subprocess.run(["node", "--input-type=module", "-e", script], capture_output=True, text=True, check=True)
    assert json.loads(res.stdout) == esperado
