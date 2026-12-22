"""tests/unit/test_arquitectura_estructura.py — Las reglas de estructura detectan lo que prohíben."""

from pathlib import Path

from tests.unit.arquitectura.estructura import (
    EXCEPCIONES_DECLARADAS,
    verify_jinja_only_where_loaded,
    verify_no_composition_in_routers,
    verify_no_empty_folders,
)

ROUTER = "src/infrastructure/fastapi/routers/x_routes.py"


def _crear(raiz: Path, ruta: str, contenido: str = "") -> None:
    destino = raiz / ruta
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(contenido, encoding="utf-8")


def test_detecta_gitkeep_y_paquete_vacio(tmp_path: Path) -> None:
    _crear(tmp_path, "tests/.gitkeep")
    _crear(tmp_path, "src/vacio/__init__.py")
    _crear(tmp_path, "src/con_modulo/__init__.py")
    _crear(tmp_path, "src/con_modulo/algo.py")

    errores = verify_no_empty_folders(tmp_path)

    assert len(errores) == 2
    assert any("tests/.gitkeep" in e for e in errores)
    assert any("src/vacio" in e for e in errores)


def test_detecta_armado_en_router_y_excepcion_vencida(tmp_path: Path) -> None:
    _crear(tmp_path, ROUTER, "caso = SubmitLeadUseCase()\ncliente = paquete.SmtpGateway()\n")

    errores = verify_no_composition_in_routers(tmp_path, pendientes=frozenset({(ROUTER, "OtroUseCase")}))

    assert sum("ARMADO EN ROUTER" in e for e in errores) == 2
    assert sum("EXCEPCIÓN VENCIDA" in e for e in errores) == 1


def test_detecta_jinja_fuera_del_modulo_permitido(tmp_path: Path) -> None:
    _crear(tmp_path, "src/infrastructure/plantillas/motor.py", "from jinja2 import Environment\n")
    _crear(tmp_path, "src/adapters/x.py", "import jinja2\n")
    _crear(tmp_path, "src/infrastructure/fastapi/dependencies.py", "from fastapi.templating import Jinja2Templates\n")

    errores = verify_jinja_only_where_loaded(tmp_path)

    assert any("src/adapters/x.py:1 importa 'jinja2'" in e for e in errores)
    assert any("src/infrastructure/fastapi/dependencies.py:1" in e for e in errores)


def test_tailwind_esta_declarada_y_ssr_removida() -> None:
    assert set(EXCEPCIONES_DECLARADAS) == {"tailwind"}


def test_los_routers_del_repo_no_componen_dependencias() -> None:
    assert not verify_no_composition_in_routers()


def test_jinja_solo_donde_se_carga_en_el_repo() -> None:
    assert not verify_jinja_only_where_loaded()
