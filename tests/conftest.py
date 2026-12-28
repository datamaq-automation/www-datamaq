"""tests/conftest.py — Fixtures compartidas para los tests de datamaq.com.ar."""

import os
import tempfile

import pytest

# Antes de importar la app: Settings acepta claves de ejemplo solo en development y test.
os.environ["ENVIRONMENT"] = "test"
# Los tests no escriben en la base de desarrollo ni en producción: usan un SQLite temporal propio, salvo que el entorno
# traiga una DATABASE_URL. Uno por proceso: pytest-xdist les pasa a todos el entorno del principal, y dos que crean
# las tablas del mismo archivo a la vez chocan («table leads already exists»).
if os.environ.get("DATABASE_URL") == os.environ.get("DATABASE_URL_DE_PRUEBA"):
    _base = f"sqlite+aiosqlite:///{tempfile.mkdtemp(prefix='datamaq_tests_')}/leads_test.db"
    os.environ["DATABASE_URL"] = os.environ["DATABASE_URL_DE_PRUEBA"] = _base

from collections.abc import Generator
from pathlib import Path

from src.application.content.dtos.content_dto import ContenidoModel
from src.infrastructure.fastapi.middleware import _rate_store
from src.infrastructure.plantillas.generador import generar_sitio_publico
from src.infrastructure.settings.config import config


@pytest.fixture(scope="session", autouse=True)
def asegurar_sitio_publico(tmp_path_factory: pytest.TempPathFactory) -> Generator[Path, None, None]:
    """Genera public/ en un directorio temporal por sesión (nunca reutiliza un public/ previo)."""
    dir_public = tmp_path_factory.mktemp("public")
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(config, "PUBLIC_DIR", str(dir_public))
        generar_sitio_publico(public_dir=dir_public)
        yield dir_public


@pytest.fixture(autouse=True)
def reset_rate_limit_store() -> Generator[None, None, None]:
    """Limpia el almacenamiento en memoria de rate-limiting antes y después de cada test."""
    _rate_store.clear()
    yield
    _rate_store.clear()


@pytest.fixture
def mock_contenido() -> ContenidoModel:
    """ContenidoModel mínimo y válido para tests de rutas."""
    return ContenidoModel.model_validate(
        {
            "brand": {
                "brandName": "Test",
                "brandAriaLabel": "Test",
                "baseOperativa": "Test",
                "contactEmail": "test@test.com",
                "whatsappUrl": "http://test.com",
                "technician": {"name": "Test", "role": "Test", "photo": {"src": "test.jpg", "alt": "Test"}},
                "footerDescription": "Test footer description",
            },
            "content": {
                "hero": {
                    "badge": "Test",
                    "title": "Test",
                    "subtitle": "Test",
                    "responseNote": "Test",
                    "primaryCta": {"label": "Test", "href": "http://test.com"},
                    "secondaryCta": {"label": "Test", "href": "http://test.com"},
                    "benefits": [],
                    "image": {"src": "test.jpg", "alt": "Test"},
                },
                "services": {
                    "title": "Test",
                    "cards": [
                        {
                            "id": "test-service",
                            "title": "Test",
                            "description": "Test",
                            "problem": "Test problem",
                            "key_points": [],
                        }
                    ],
                },
                "navbar": {"links": []},
                "faq": {"questions": []},
                "about": {"title": "Test", "paragraphs": [], "image": {"src": "test.jpg", "alt": "Test"}},
                "profile": {"bullets": []},
                "legal": {"text": "Test"},
                "cookie_banner": {
                    "title": "Test",
                    "text": "Test",
                    "accept_label": "Aceptar",
                    "reject_label": "Rechazar",
                    "more_info_label": "Ver más",
                    "more_info_link": "/terminos-y-condiciones",
                },
                "contact": {
                    "title": "Test",
                    "subtitle": "Test",
                    "cta": "Test",
                    "alt_email": {"label": "Test", "title": "Test", "email": "test@test.com"},
                    "progress_text": "Test",
                    "privacy_note": "Test",
                    "error_message": "Test",
                    "optional_text": "Test",
                    "steps": [],
                },
                "assistance_modes": {
                    "on_site": {"label": "Campo", "description": "Test", "icon": "geo-alt-fill"},
                    "remote": {"label": "Remoto", "description": "Test", "icon": "wifi"},
                },
                "proof_strip": {"items": [{"label": "Test", "text": "Test"}]},
                "process": {
                    "eyebrow": "Test",
                    "title": "Test",
                    "steps": [{"title": "Step 1", "text": "Test"}],
                },
                "courses": {
                    "badge": "Test",
                    "title": "Test",
                    "subtitle": "Test",
                    "assistance_cta_label": "Test",
                    "assistance_cta_href": "/contact",
                },
                "cases": {"badge": "Test", "title": "Test", "subtitle": "Test"},
            },
            "seo": {
                "title": "Test",
                "description": "Test",
                "site_name": "Test",
                "canonical_url": "http://test.com",
                "og_image": "http://test.com/og.png",
            },
            "legal_pages": {
                "terms": {
                    "title": "Términos y condiciones",
                    "last_updated": "2026-06-19",
                    "introduction": "Test",
                    "sections": [{"title": "Test", "paragraphs": ["Test"]}],
                },
            },
            "footer": {
                "navigation_groups": [
                    {
                        "title": "Navegación",
                        "links": [
                            {"label": "Inicio", "href": "/"},
                            {"label": "Contacto", "href": "/contact"},
                        ],
                    },
                ],
                "cta_title": "Test",
                "cta_label": "Test",
                "whatsapp_text": "Test",
                "terms_label": "Test",
                "terms_href": "/terminos-y-condiciones",
                "copyright_suffix": "Test",
            },
        }
    )
