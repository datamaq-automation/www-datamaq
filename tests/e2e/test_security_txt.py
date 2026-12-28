"""tests/e2e/test_security_txt.py

security.txt según RFC 9116 (issue #100), servido en /.well-known/security.txt
desde data/config/security_txt.yaml.
"""

from datetime import UTC, datetime, timedelta

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from src.adapters.seo.presenters.presentador import renderizar_security_txt
from src.application.seo.dtos.seo_dto import SecurityTxtModel
from src.infrastructure.composicion.content import crear_data_service
from src.infrastructure.fastapi.app import app

BASE = "https://datamaq.com.ar"
RUTA = "/.well-known/security.txt"
# Margen para renovar Expires antes de que venza: el test falla 30 días antes.
MARGEN_RENOVACION = timedelta(days=30)


async def _get(ruta: str = RUTA, metodo: str = "GET") -> tuple[int, dict[str, str], str]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url=BASE) as ac:
        response = await ac.request(metodo, ruta)
    return response.status_code, dict(response.headers), response.text


def _campos(texto: str) -> dict[str, list[str]]:
    campos: dict[str, list[str]] = {}
    for linea in texto.splitlines():
        if not linea or linea.startswith("#"):
            continue
        nombre, _, valor = linea.partition(":")
        campos.setdefault(nombre.strip().lower(), []).append(valor.strip())
    return campos


@pytest.mark.asyncio  # type: ignore
async def test_security_txt_se_sirve_como_texto_plano_utf8() -> None:
    status, headers, _ = await _get()
    assert status == 200
    assert headers["content-type"] == "text/plain; charset=utf-8"


@pytest.mark.asyncio  # type: ignore
async def test_security_txt_admite_head() -> None:
    status, _, _ = await _get(metodo="HEAD")
    assert status == 200


@pytest.mark.asyncio  # type: ignore
async def test_security_txt_campos_obligatorios_y_canonical() -> None:
    _, _, texto = await _get()
    campos = _campos(texto)
    assert campos["contact"] == ["mailto:info@datamaq.com.ar"]
    assert len(campos["expires"]) == 1  # RFC 9116 §2.5.5: exactamente uno
    assert campos["canonical"] == [f"{BASE}{RUTA}"]
    assert campos["preferred-languages"] == ["es, en"]


@pytest.mark.asyncio  # type: ignore
async def test_security_txt_expires_vigente_y_menor_a_un_anio() -> None:
    """RFC 9116 §2.5.5: Expires a futuro y, recomendado, a menos de un año.

    Falla 30 días antes del vencimiento para que se renueve en
    data/config/security_txt.yaml antes de publicar un archivo vencido.
    """
    _, _, texto = await _get()
    expires = datetime.fromisoformat(_campos(texto)["expires"][0].replace("Z", "+00:00"))
    ahora = datetime.now(UTC)
    assert expires - ahora > MARGEN_RENOVACION, "Renovar Expires en data/config/security_txt.yaml"
    assert expires - ahora <= timedelta(days=366)


def test_security_txt_expires_en_utc_iso8601() -> None:
    modelo: SecurityTxtModel = crear_data_service().get_security_txt()
    texto: str = renderizar_security_txt(modelo, f"{BASE}{RUTA}")
    valor = _campos(texto)["expires"][0]
    assert valor.endswith("Z")
    datetime.fromisoformat(valor.replace("Z", "+00:00"))


def test_security_txt_modelo_exige_contacto() -> None:
    with pytest.raises(ValidationError):
        SecurityTxtModel.model_validate({"contact": [], "expires": "2027-01-01T00:00:00Z"})


def test_security_txt_modelo_exige_expires_con_zona() -> None:
    with pytest.raises(ValidationError):
        SecurityTxtModel.model_validate({"contact": ["mailto:a@b.c"], "expires": "2027-01-01T00:00:00"})
