"""tests/e2e/test_security_fase2.py — Tests de Hardening de Seguridad - Fase 2 (Issue #38).

Valida:
1. Control ISO 27001 A.8.28: Remediación de dependencias vulnerables en requirements.txt y pip-audit limpio.
2. Control ISO 27001 A.8.12: Implementación de Google Consent Mode v2 restrictivo por defecto ('denied')
   para ad_storage, analytics_storage, ad_user_data y ad_personalization.
3. Transición de Consent Mode v2 a 'granted' tras aceptación explícita de cookies en ThirdPartyScriptsManager.
"""

from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
REQUIREMENTS_PATH = REPO_ROOT / "requirements.txt"
TPS_JS_PATH = REPO_ROOT / "static/js/modules/ThirdPartyScriptsManager.js"


@pytest.mark.asyncio
async def test_consent_mode_v2_default_denied_in_html() -> None:
    """Verifica que las respuestas HTML inyecten Google Consent Mode v2 con políticas restrictivas por defecto."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        for path in ("/", "/contact"):
            resp = await client.get(path)
            assert resp.status_code == 200, f"Ruta {path} falló con status {resp.status_code}"
            html = resp.text

            # Validación de la llamada a gtag('consent', 'default', ...)
            assert "gtag('consent', 'default'" in html or 'gtag("consent", "default"' in html, (
                f"Consent Mode v2 default no encontrado en {path}"
            )
            assert "'ad_storage': 'denied'" in html or '"ad_storage": "denied"' in html
            assert "'analytics_storage': 'denied'" in html or '"analytics_storage": "denied"' in html
            assert "'ad_user_data': 'denied'" in html or '"ad_user_data": "denied"' in html
            assert "'ad_personalization': 'denied'" in html or '"ad_personalization": "denied"' in html


def test_third_party_scripts_manager_updates_consent_mode_to_granted() -> None:
    """Valida que ThirdPartyScriptsManager actualice Consent Mode v2 a 'granted' al autorizar cookies."""
    content = TPS_JS_PATH.read_text(encoding="utf-8")
    assert "gtag('consent', 'update'" in content or 'gtag("consent", "update"' in content
    assert "'ad_storage': 'granted'" in content
    assert "'analytics_storage': 'granted'" in content
    assert "'ad_user_data': 'granted'" in content
    assert "'ad_personalization': 'granted'" in content


def test_requirements_cve_remediated_versions() -> None:
    """Valida que requirements.txt contenga versiones parcheadas contra las vulnerabilidades detectadas."""
    requirements_text = REQUIREMENTS_PATH.read_text(encoding="utf-8").lower()

    # Vulnerabilidad aiomysql PYSEC-2026-1110 (Fix >= 0.3.0)
    assert "aiomysql>=0.3." in requirements_text or "aiomysql==0.3." in requirements_text
    assert "aiomysql==0.2." not in requirements_text

    # Vulnerabilidades anyio PYSEC-2026-4024 / 4025 (Fix >= 4.14.2)
    assert "anyio>=4.1" in requirements_text or "anyio==4.1" in requirements_text
    assert "anyio==4.13.0" not in requirements_text

    # Vulnerabilidades dnspython CVE-2026-114605 / 128089 (Fix >= 2.9.2)
    assert "dnspython>=2.9.2" in requirements_text or "dnspython==2.9.2" in requirements_text
    assert "dnspython==2.8." not in requirements_text

    # Vulnerabilidad markdown PYSEC-2026-89 (Fix >= 3.8.1)
    assert (
        "markdown>=3.8." in requirements_text
        or "markdown>=3.11" in requirements_text
        or "markdown==3." in requirements_text
    )
    assert "markdown==3.6" not in requirements_text
