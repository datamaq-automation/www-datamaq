"""tests/unit/test_architecture_rules.py — Pruebas unitarias para las nuevas reglas del Guantelete."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest

from tests.deploy.test_deploy import verify_deploy_sin_config_real_ni_secretos
from tests.docs.test_documentacion import verify_rutas_en_backticks
from tests.frontend.test_css import verify_css_reglas
from tests.frontend.test_js_html import verify_js_html_reglas
from tests.scripts.test_convenciones import verify_convenciones_scripts_shell
from tests.test_architecture import (
    verify_application_and_adapters_layers,
    verify_arbol_canonico,
    verify_domain_isolation,
    verify_excepciones_validas,
    verify_function_arg_types,
    verify_jinja2_isolation,
    verify_no_absolute_external_paths_in_tests,
    verify_no_any_and_no_bare_collections,
    verify_no_os_environ_direct_access,
    verify_no_raw_sql_formatting,
    verify_no_unparseable_files,
    verify_ports_hygiene,
    verify_sin_carpetas_vacias,
)

_CUMPLE = {
    ".css": ".a { display: block; }\n",
    ".html": "<p>x</p>\n",
    ".sh": "#!/usr/bin/env bash\n# scripts/a.sh — Ejemplo.\nset -euo pipefail\necho a\n",
}


def _write(base: Path, rel: str, content: str = "") -> None:
    target = base / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def _write_excepcion(base: Path, regla: str, ruta: str) -> None:
    """Declara una única excepción en tests/excepciones.py."""
    _write(
        base,
        "tests/excepciones.py",
        "from dataclasses import dataclass\n"
        "@dataclass(frozen=True)\n"
        "class Excepcion:\n"
        "    regla: str\n"
        "    ruta: str\n"
        "    motivo: str\n"
        "    issue: str\n"
        "EXCEPCIONES = (\n"
        f"    Excepcion({regla!r}, {ruta!r}, 'deuda', 'https://github.com/org/repo/issues/1'),\n"
        ")\n",
    )


def test_regla_5_bloquea_salto_de_capa_en_routers_y_cli(tmp_path: Path) -> None:
    """Routers y CLI no pueden importar src.domain.*.services directamente."""
    _write(
        tmp_path,
        "src/infrastructure/fastapi/routers/api.py",
        "from src.domain.asistente.services.hmm import ClasificadorHMM\n",
    )
    _write(
        tmp_path,
        "src/infrastructure/cli/tarea.py",
        "from src.domain.asistente.services.clustering import kmeans\n",
    )
    _write(
        tmp_path,
        "src/infrastructure/composicion/asistente.py",
        "from src.domain.asistente.services.hmm import ClasificadorHMM\n",
    )

    errors = verify_application_and_adapters_layers(tmp_path)
    assert len(errors) == 2
    assert any("routers/api.py" in e for e in errors)
    assert any("cli/tarea.py" in e for e in errors)


def test_ports_hygiene_detecta_dataclass_y_sufijo_faltante(tmp_path: Path) -> None:
    """ports.py solo permite Protocol/ABC terminados en Repository o Gateway."""
    _write(
        tmp_path,
        "src/domain/ventas/ports.py",
        "from dataclasses import dataclass\n"
        "from typing import Protocol\n"
        "@dataclass\n"
        "class ItemDto:\n"
        "    id: str\n"
        "class CanalChatwoot(Protocol):\n"
        "    pass\n"
        "class VentasRepository(Protocol):\n"
        "    pass\n",
    )

    errors = verify_ports_hygiene(tmp_path)
    assert any("ItemDto" in e and "Protocol/ABC" in e for e in errors)
    assert any("CanalChatwoot" in e and "Repository" in e for e in errors)
    assert not any("VentasRepository" in e for e in errors)


def test_jinja2_isolation_bloquea_imports_y_html_literal(tmp_path: Path) -> None:
    """Regla 10: Jinja2 solo en plantillas/, sin TemplateResponse ni HTML literal."""
    _write(tmp_path, "src/infrastructure/plantillas/entorno.py", "import jinja2\n")
    _write(tmp_path, "src/adapters/correo/gateways/smtp.py", "import jinja2\n")
    _write(
        tmp_path,
        "src/infrastructure/fastapi/routers/web.py",
        "from fastapi.templating import Jinja2Templates\nHTML = '<!DOCTYPE html><html></html>'\n",
    )

    errors = verify_jinja2_isolation(tmp_path)
    assert any("smtp.py" in e for e in errors)
    assert any("Jinja2Templates" in e or "fastapi.templating" in e for e in errors)
    assert any("HTML LITERAL VIOLADO" in e for e in errors)
    assert not any("entorno.py" in e for e in errors)


def test_regla_9_arbol_excepciones_y_caducidad(tmp_path: Path) -> None:
    """Regla 9: valida excepciones, detecta archivos fuera del árbol y caduca excepciones sin uso."""
    _write(tmp_path, "src/main.py", "")
    _write(tmp_path, "src/extra/fuera.py", "")
    _write(tmp_path, "tests/test_dummy.py", "def test_arbol_canonico():\n    pass\n")
    _write(
        tmp_path,
        "tests/excepciones.py",
        "from dataclasses import dataclass\n"
        "@dataclass(frozen=True)\n"
        "class Excepcion:\n"
        "    regla: str\n"
        "    ruta: str\n"
        "    motivo: str\n"
        "    issue: str\n"
        "EXCEPCIONES = (\n"
        "    Excepcion('test_arbol_canonico', 'src/extra/fuera.py', 'deuda', 'https://github.com/org/repo/issues/1'),\n"
        ")\n",
    )

    assert verify_excepciones_validas(tmp_path) == []
    assert verify_arbol_canonico(tmp_path) == []

    # Al borrar el archivo exento, la excepción caduca
    (tmp_path / "src/extra/fuera.py").unlink()
    expired = verify_arbol_canonico(tmp_path)
    assert any("CADUCADA" in e for e in expired)


def test_sin_carpetas_vacias_detecta_gitkeep_y_solo_init(tmp_path: Path) -> None:
    """Regla 9: prohíbe .gitkeep y paquetes con solo __init__.py."""
    _write(tmp_path, "src/domain/__init__.py", "")
    _write(tmp_path, "src/adapters/.gitkeep", "")

    errors = verify_sin_carpetas_vacias(tmp_path)
    assert any("src/domain/" in e for e in errors)
    assert any(".gitkeep" in e for e in errors)


@pytest.mark.parametrize(
    ("verificar", "regla", "ruta", "malo"),
    [
        (
            verify_ports_hygiene,
            "test_ports_hygiene",
            "src/domain/x/ports.py",
            "class A:\n    pass\n",
        ),
        (
            verify_jinja2_isolation,
            "test_jinja2_isolation",
            "src/adapters/x/gateways/a.py",
            "import jinja2\n",
        ),
        (
            verify_no_any_and_no_bare_collections,
            "test_no_any_and_no_bare_collections",
            "src/domain/x/entities.py",
            "def f(a: list) -> None: ...\n",
        ),
        (
            verify_no_absolute_external_paths_in_tests,
            "test_no_absolute_external_paths_in_tests",
            "tests/unit/test_a.py",
            "RUTA = '/ho" + "me/alguien/x'\n",
        ),
        (
            verify_deploy_sin_config_real_ni_secretos,
            "test_deploy_sin_config_real_ni_secretos",
            "deploy/nota.txt",
            "password=claveRealMuyLarga\n",
        ),
        (
            verify_rutas_en_backticks,
            "test_rutas_en_backticks_existen",
            "docs/a.md",
            "`src/no.py`\n",
        ),
        (verify_css_reglas, "test_css_reglas", "static/css/a.css", ".a { color: #000; }\n"),
        (verify_css_reglas, "test_css_reglas", "public/a.html", "<p style='a'>x</p>\n"),
        (verify_js_html_reglas, "test_js_html_reglas", "public/a.html", "<script>a()</script>\n"),
        (
            verify_convenciones_scripts_shell,
            "test_convenciones_scripts_shell",
            "scripts/a.sh",
            "echo a\n",
        ),
    ],
)
def test_excepcion_exime_y_caduca_cuando_la_ruta_ya_cumple(
    tmp_path: Path,
    verificar: Callable[[Path], list[str]],
    regla: str,
    ruta: str,
    malo: str,
) -> None:
    """Regla 9: la excepción exime mientras hay violación y caduca cuando el archivo cumple."""
    _write(tmp_path, ruta, malo)
    assert verificar(tmp_path)

    _write_excepcion(tmp_path, regla, ruta)
    assert verificar(tmp_path) == []

    _write(tmp_path, ruta, _CUMPLE.get(Path(ruta).suffix, "X = 1\n"))
    errors = verificar(tmp_path)
    assert len(errors) == 1
    assert "CADUCADA" in errors[0]


def test_archivo_con_sintaxis_rota_falla(tmp_path: Path) -> None:
    """Un archivo que no se puede analizar no pasa por omisión."""
    _write(tmp_path, "src/domain/x/entities.py", "import pandas\ndef (\n")
    _write(tmp_path, "tests/unit/test_x.py", "X = 1\n")

    errors = verify_no_unparseable_files(tmp_path)
    assert len(errors) == 1
    assert "src/domain/x/entities.py" in errors[0]


@pytest.mark.parametrize(
    "codigo",
    [
        "import yaml\n",
        "import markdown\n",
        "from httpx import Client\n",
        "from src import infrastructure\n",
        "from src.infrastructure.settings.config import get_settings\n",
        "def f(r: str) -> str:\n    return open(r).read()\n",
        "from pathlib import Path\ndef f(r: Path) -> str:\n    return r.read_text()\n",
    ],
)
def test_application_rechaza_librerias_y_archivos(tmp_path: Path, codigo: str) -> None:
    """application solo usa stdlib, pydantic y domain, y no lee ni escribe archivos (reglas 1 y 3)."""
    _write(tmp_path, "src/application/x/use_cases/a.py", codigo)
    assert len(verify_application_and_adapters_layers(tmp_path)) == 1


def test_application_acepta_sus_dependencias(tmp_path: Path) -> None:
    """stdlib, pydantic, domain y la propia application están permitidos."""
    _write(
        tmp_path,
        "src/application/x/use_cases/a.py",
        "import logging\n"
        "from pydantic import BaseModel\n"
        "from src.domain.x.ports import XPort\n"
        "from src.application.x.dtos import XDto\n",
    )
    assert verify_application_and_adapters_layers(tmp_path) == []


def test_domain_rechaza_archivos(tmp_path: Path) -> None:
    """El dominio recibe los datos ya cargados: no abre archivos."""
    _write(tmp_path, "src/domain/x/services.py", "def f(r: str) -> str:\n    return open(r).read()\n")
    assert len(verify_domain_isolation(tmp_path)) == 1


def test_regla_5_no_se_esquiva_importando_el_paquete(tmp_path: Path) -> None:
    """`from src.domain.x import services` es el mismo salto de capa que importar el módulo."""
    _write(tmp_path, "src/infrastructure/fastapi/routers/a.py", "from src.domain.x import services\n")
    _write(tmp_path, "src/adapters/x/gateways/a.py", "from src import infrastructure\n")
    errors = verify_application_and_adapters_layers(tmp_path)
    assert len(errors) == 2


def test_capas_admiten_excepcion_declarada(tmp_path: Path) -> None:
    """Un proyecto existente puede declarar la deuda de una capa mientras la corrige."""
    ruta = "src/application/x/use_cases/a.py"
    _write(tmp_path, ruta, "import yaml\n")
    _write_excepcion(tmp_path, "test_application_and_adapters_layers", ruta)
    assert verify_application_and_adapters_layers(tmp_path) == []

    _write(tmp_path, ruta, "import json\n")
    assert any("CADUCADA" in e for e in verify_application_and_adapters_layers(tmp_path))


@pytest.mark.parametrize(
    "codigo",
    [
        "import os\nA = os.getenv('A')\n",
        "import os\nA = os.environ['A']\n",
        "import os\nA = os.environ.get('A')\n",
        "import os as so\nA = so.environ.get('A')\n",
        "from os import getenv\nA = getenv('A')\n",
        "from os import environ as e\nA = e['A']\n",
    ],
)
@pytest.mark.parametrize("ruta", ["src/adapters/x/gateways/a.py", "src/infrastructure/settings/config.py"])
def test_entorno_solo_por_base_settings(tmp_path: Path, ruta: str, codigo: str) -> None:
    """Ninguna forma de leer el entorno evita la validación de BaseSettings, tampoco en config.py."""
    _write(tmp_path, ruta, codigo)
    assert len(verify_no_os_environ_direct_access(tmp_path)) == 1


def test_os_sin_entorno_esta_permitido(tmp_path: Path) -> None:
    """Usar os para otra cosa no es una violación."""
    _write(tmp_path, "src/infrastructure/cli/a.py", "import os\nfrom os import path\nA = os.sep\n")
    assert verify_no_os_environ_direct_access(tmp_path) == []


@pytest.mark.parametrize(
    "codigo",
    [
        "from jinja2 import Environment\nE = Environment()\n",
        "from jinja2 import Environment, Undefined\nE = Environment(undefined=Undefined)\n",
        "import jinja2\nE = jinja2.Environment()\n",
        "import jinja2 as j\nE = j.Environment()\n",
        "from jinja2.sandbox import SandboxedEnvironment as S\nE = S()\n",
        "from jinja2 import Template\nT = Template('{{ a }}')\n",
    ],
)
def test_jinja2_exige_strict_undefined(tmp_path: Path, codigo: str) -> None:
    """Sin StrictUndefined, una variable faltante deja un hueco en la página en vez de fallar."""
    _write(tmp_path, "src/infrastructure/plantillas/entorno.py", codigo)
    errors = verify_jinja2_isolation(tmp_path)
    assert len(errors) == 1
    assert "StrictUndefined" in errors[0]


@pytest.mark.parametrize(
    "codigo",
    [
        "from jinja2 import Environment, StrictUndefined\n"
        "def crear_entorno() -> Environment:\n"
        "    return Environment(undefined=StrictUndefined)\n",
        "import jinja2\nE = jinja2.Environment(undefined=jinja2.StrictUndefined)\n",
    ],
)
def test_jinja2_acepta_strict_undefined(tmp_path: Path, codigo: str) -> None:
    """El entorno del spec pasa."""
    _write(tmp_path, "src/infrastructure/plantillas/entorno.py", codigo)
    assert verify_jinja2_isolation(tmp_path) == []


def test_jinja2_detecta_template_response_como_metodo(tmp_path: Path) -> None:
    """`plantillas.TemplateResponse(...)` es el uso habitual, no el nombre suelto."""
    _write(tmp_path, "src/infrastructure/plantillas/entorno.py", "import jinja2\n")
    _write(
        tmp_path,
        "src/infrastructure/fastapi/routers/web.py",
        "def f(p: object) -> object:\n    return p.TemplateResponse('a.html')\n",
    )
    assert any("web.py" in e for e in verify_jinja2_isolation(tmp_path))


def test_parametros_por_nombre_y_variables_llevan_tipo(tmp_path: Path) -> None:
    """La regla 7 alcanza a todos los parámetros, no solo a los posicionales."""
    _write(
        tmp_path,
        "src/domain/x/services.py",
        "def f(a, /, b, *args, c, **kwargs) -> None: ...\n"
        "def g(a: int, /, *args: int, c: int, **kwargs: int) -> None: ...\n",
    )
    assert len(verify_function_arg_types(tmp_path)) == 5


@pytest.mark.parametrize(
    "codigo",
    [
        "from sqlalchemy import text\nQ = text(f'select {a}')\n",
        "from sqlalchemy import text\nQ = text('select ' + a)\n",
        "from sqlalchemy import text as t\nQ = t('select %s' % a)\n",
        "import sqlalchemy as sa\nQ = sa.text('select {}'.format(a))\n",
    ],
)
def test_sql_armado_con_texto_se_detecta(tmp_path: Path, codigo: str) -> None:
    """Cualquier forma de llamar a text() con SQL armado es una violación."""
    _write(tmp_path, "src/infrastructure/x/a.py", codigo)
    assert len(verify_no_raw_sql_formatting(tmp_path)) == 1


def test_sql_con_parametros_o_partido_en_literales_pasa(tmp_path: Path) -> None:
    """Los parámetros enlazados y los literales partidos en líneas son seguros."""
    _write(
        tmp_path,
        "src/infrastructure/x/a.py",
        "from sqlalchemy import text\nA = text('select :a').bindparams(a=1)\nB = text('select a ' + 'from b')\n",
    )
    assert verify_no_raw_sql_formatting(tmp_path) == []
