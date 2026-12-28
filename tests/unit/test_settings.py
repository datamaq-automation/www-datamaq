"""tests/unit/test_settings.py — La configuración insegura no arranca fuera de desarrollo."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from src.infrastructure.settings.config import CLAVES_OBLIGATORIAS, Settings
from tests.test_architecture import find_project_root

VALORES_REALES = {
    "DATABASE_URL": "mysql+aiomysql://usuario:claveprivada@servidor/base",
    "TURNSTILE_SITE_KEY": "0x4AAAAAAAsitiodeprueba",
    "TURNSTILE_SECRET_KEY": "0x4AAAAAAAsecretodeprueba",
}


@pytest.fixture(autouse=True)
def _sin_configuracion_externa(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Aísla la prueba del .env y de las variables de quien la ejecuta."""
    monkeypatch.setitem(Settings.model_config, "env_file", tmp_path / ".env")
    for nombre in Settings.model_fields:
        monkeypatch.delenv(nombre, raising=False)


def _definir(monkeypatch: pytest.MonkeyPatch, **valores: str) -> None:
    for nombre, valor in valores.items():
        monkeypatch.setenv(nombre, valor)


def _valor_de_ejemplo(clave: str) -> str:
    for linea in (find_project_root() / ".env.example").read_text(encoding="utf-8").splitlines():
        if linea.startswith(f"{clave}="):
            return linea.partition("=")[2]
    raise AssertionError(f"falta {clave} en .env.example")


def test_las_claves_reales_de_la_prueba_cubren_las_obligatorias() -> None:
    assert set(VALORES_REALES) == set(CLAVES_OBLIGATORIAS)


@pytest.mark.parametrize("entorno", ["production", "staging", "prod"])
@pytest.mark.parametrize("clave", CLAVES_OBLIGATORIAS)
@pytest.mark.parametrize("valor", [None, "", "   ", "de ejemplo"])
def test_no_arranca_sin_clave_real(
    monkeypatch: pytest.MonkeyPatch, entorno: str, clave: str, valor: str | None
) -> None:
    """Falta la clave, está vacía o conserva el valor de .env.example."""
    _definir(monkeypatch, ENVIRONMENT=entorno, **VALORES_REALES)
    monkeypatch.delenv(clave)
    if valor is not None:
        monkeypatch.setenv(clave, _valor_de_ejemplo(clave) if valor == "de ejemplo" else valor)
    with pytest.raises(ValidationError, match=f"para {clave} ") as error:
        Settings()
    otras = [n for n in CLAVES_OBLIGATORIAS if n != clave]
    assert not any(n in str(error.value) for n in otras)


def test_sin_environment_se_asume_produccion() -> None:
    """Olvidar ENVIRONMENT en el servidor no desactiva el control."""
    with pytest.raises(ValidationError, match="TURNSTILE_SECRET_KEY"):
        Settings()


@pytest.mark.parametrize("nombre", ["ENVIRONMENT", "APP_ENV", "ENV"])
def test_los_nombres_anteriores_del_entorno_siguen_valiendo(monkeypatch: pytest.MonkeyPatch, nombre: str) -> None:
    _definir(monkeypatch, **{nombre: "Staging"}, **VALORES_REALES)
    ajustes = Settings()
    assert ajustes.ENVIRONMENT == "staging"
    assert ajustes.IS_STAGING


def test_environment_manda_sobre_los_nombres_anteriores(monkeypatch: pytest.MonkeyPatch) -> None:
    _definir(monkeypatch, ENVIRONMENT="production", APP_ENV="staging", ENV="development", **VALORES_REALES)
    assert Settings().ENVIRONMENT == "production"


@pytest.mark.parametrize("entorno", ["production", "staging", "prod"])
def test_con_claves_reales_arranca_y_verifica_turnstile(monkeypatch: pytest.MonkeyPatch, entorno: str) -> None:
    _definir(monkeypatch, ENVIRONMENT=entorno, **VALORES_REALES)
    ajustes = Settings()
    assert ajustes.TURNSTILE_ENABLED
    assert ajustes.TURNSTILE_SECRET_KEY == VALORES_REALES["TURNSTILE_SECRET_KEY"]


@pytest.mark.parametrize("entorno", ["development", "test"])
def test_desarrollo_acepta_las_claves_de_ejemplo(monkeypatch: pytest.MonkeyPatch, entorno: str) -> None:
    _definir(monkeypatch, ENVIRONMENT=entorno, **{c: _valor_de_ejemplo(c) for c in CLAVES_OBLIGATORIAS})
    ajustes = Settings()
    assert ajustes.ENVIRONMENT == entorno
    assert not ajustes.TURNSTILE_ENABLED


def test_el_error_no_muestra_secretos(monkeypatch: pytest.MonkeyPatch) -> None:
    """El error de arranque termina en los logs: nombra la clave, no los valores."""
    _definir(monkeypatch, ENVIRONMENT="production", **VALORES_REALES)
    monkeypatch.delenv("TURNSTILE_SECRET_KEY")
    with pytest.raises(ValidationError) as error:
        Settings()
    assert "claveprivada" not in str(error.value)


def test_el_ejemplo_arranca_en_desarrollo(tmp_path: Path) -> None:
    """Copiar .env.example a .env alcanza para trabajar en local."""
    ejemplo = (find_project_root() / ".env.example").read_text(encoding="utf-8")
    (tmp_path / ".env").write_text(ejemplo, encoding="utf-8")
    assert Settings().ENVIRONMENT == "development"


def test_el_registro_dice_si_el_entorno_se_asumio(monkeypatch: pytest.MonkeyPatch) -> None:
    _definir(monkeypatch, **VALORES_REALES)
    assert Settings().describir_entorno() == "production (asumido: falta ENVIRONMENT)"
    monkeypatch.setenv("ENV", "staging")
    assert Settings().describir_entorno() == "staging"
