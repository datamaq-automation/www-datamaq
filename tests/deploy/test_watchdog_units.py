"""tests/deploy/test_watchdog_units.py — Las units de deploy/ apuntan a archivos del repo y no llevan secretos (datamaq#268)."""

import configparser
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DEPLOY = RAIZ / "deploy"
DESPLIEGUE = "/var/www/www-datamaq"
SERVICIO = "watchdog_leads.service"
TIMER = "watchdog_leads.timer"


def _unit(nombre: str) -> configparser.ConfigParser:
    cp = configparser.ConfigParser(strict=False, interpolation=None)
    cp.optionxform = str  # type: ignore[assignment,method-assign]  # systemd distingue mayúsculas
    cp.read_string((DEPLOY / f"{nombre}.ejemplo").read_text(encoding="utf-8"))
    return cp


def test_execstart_apunta_a_un_script_del_repo() -> None:
    ruta = _unit(SERVICIO)["Service"]["ExecStart"].split()[-1]

    assert ruta.startswith(f"{DESPLIEGUE}/")
    assert (RAIZ / ruta.removeprefix(f"{DESPLIEGUE}/")).is_file()


def test_working_directory_y_archivo_de_entorno_en_el_despliegue() -> None:
    servicio = _unit(SERVICIO)["Service"]

    assert servicio["WorkingDirectory"] == DESPLIEGUE
    # Solo se compara la ruta: el archivo .env no se lee.
    assert servicio["EnvironmentFile"] == f"{DESPLIEGUE}/.env"


def test_servicio_corre_una_vez_y_sin_privilegios() -> None:
    servicio = _unit(SERVICIO)["Service"]

    assert servicio["Type"] == "oneshot"
    assert servicio["User"] == "datamaq"
    assert servicio["Group"] == "datamaq"


def test_timer_dispara_el_servicio_que_existe() -> None:
    unidad = _unit(TIMER)["Timer"]["Unit"]

    assert unidad == SERVICIO
    assert (DEPLOY / f"{unidad}.ejemplo").is_file()


def test_units_no_declaran_secretos_en_claro() -> None:
    for nombre in (SERVICIO, TIMER):
        for seccion in _unit(nombre).values():
            for clave, valor in seccion.items():
                if clave.startswith("Environment"):
                    assert not any(p in valor.upper() for p in ("TOKEN", "SECRET", "PASSWORD", "KEY")), (nombre, clave)
