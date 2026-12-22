"""tests/e2e/test_tracking_entorno.py — Guard de desarrollo y orden de contacto directo.

Cubre dos pendientes de docs/ga4-sin-eventos-lead-oct2026.md:
- Pendiente 3: no se inyectan IDs de GA4, Ads ni Clarity en DEBUG, y los scripts de terceros
  no se cargan en localhost / 127.0.0.1 (así el tráfico de desarrollo no contamina las propiedades).
- Pendiente 4: los enlaces mailto: de EmailProtector existen antes de que se engancha el listener
  de DirectContactTracker. Es un orden de inicialización, y estos tests lo fijan.
"""

import re
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from src.application.content.use_cases.data_service import DataService
from src.infrastructure.fastapi.app import app
from src.infrastructure.plantillas.ctx_sitio import contexto_home
from src.infrastructure.plantillas.motor import renderizar, ruta_archivo_publico
from src.infrastructure.settings import config

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TPS_JS = REPO_ROOT / "static/js/medicion/arranque.js"
TPS_DOMINIO_JS = REPO_ROOT / "static/js/medicion/dominio.js"
APP_JS = REPO_ROOT / "static/js/app.js"
EMAIL_JS = REPO_ROOT / "static/js/contacto/vista.js"

GA_ID_PRUEBA = "G-PRUEBAXYZ1"


async def _home_html() -> str:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/")
    return response.text


@pytest.mark.asyncio
async def test_debug_no_inyecta_ids_de_terceros(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(config, "DEBUG", True)
    monkeypatch.setattr(config, "GOOGLE_ANALYTICS_ID", GA_ID_PRUEBA)
    html = await _home_html()
    assert GA_ID_PRUEBA not in html
    assert "gaId: ''" in html


@pytest.mark.asyncio
async def test_produccion_inyecta_ids_de_terceros(monkeypatch: pytest.MonkeyPatch, tmp_path: Path):
    monkeypatch.setattr(config, "DEBUG", False)
    monkeypatch.setattr(config, "GOOGLE_ANALYTICS_ID", GA_ID_PRUEBA)
    service = DataService(data_dir=config.DATA_DIR)
    plantilla, ctx = contexto_home(service.get_contenido(), service)
    destino = ruta_archivo_publico("/", public_dir=tmp_path)
    destino.write_text(renderizar(plantilla, ctx), encoding="utf-8")
    monkeypatch.setattr(config, "PUBLIC_DIR", str(tmp_path))
    html = await _home_html()
    assert f"gaId: '{GA_ID_PRUEBA}'" in html


def test_guard_de_localhost_exporta_ambos_hosts():
    contenido = TPS_DOMINIO_JS.read_text(encoding="utf-8")
    assert "HOSTNAMES_LOCALES = Object.freeze(['localhost', '127.0.0.1'])" in contenido
    assert "export const esEntornoLocal" in contenido


def test_guard_de_localhost_sale_antes_del_shim_de_gtag():
    """El early return tiene que ir antes de crear window.gtag, o los módulos verían gtag en local."""
    contenido = TPS_JS.read_text(encoding="utf-8")
    cuerpo = contenido[contenido.index("export const loadThirdPartyScripts") :]
    guard = cuerpo.index("esEntornoLocal(window.location.hostname)")
    shim = cuerpo.index("window.gtag = window.gtag")
    assert guard < shim
    assert "return;" in cuerpo[guard:shim]


def test_email_protector_crea_mailto_sincrono():
    """EmailProtector arma href mailto: dentro de initEmailProtection, sin await ni timers."""
    contenido = EMAIL_JS.read_text(encoding="utf-8")
    assert "setAttribute('href', `mailto:${email}`)" in contenido
    assert "setTimeout" not in contenido
    assert "await" not in contenido


def test_email_protector_se_inicializa_antes_del_contacto_directo():
    """Si el orden se invierte, DirectContactTracker no ve los mailto: y esos clics no se registran."""
    contenido = APP_JS.read_text(encoding="utf-8")
    protector = contenido.index("initEmailProtection();")
    contacto = contenido.index("initDirectContactTracking();")
    assert protector < contacto


def test_contacto_directo_engancha_mailto_con_selector_del_href():
    contenido = (REPO_ROOT / "static/js/contacto/vista.js").read_text(encoding="utf-8")
    assert re.search(r"querySelectorAll\('a\[href\^=\"mailto:\"\]'\)", contenido)
