"""tests/unit/test_lectura_de_datos.py — data/ se lee por un puerto; los casos de uso no conocen los archivos."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import logging
from pathlib import Path

import pytest

from src.adapters.content.gateways.yaml_datos import YamlDatosGateway
from src.application.content.use_cases.data_service import DataService
from src.domain.common.exceptions import DatosIlegiblesError
from src.domain.content.ports import DatosGateway, HtmlGateway

INSTRUCTORES = {"instructores": [{"id": "ana", "name": "Ana", "role": "Docente", "photo": "a.webp", "bio": "Bio"}]}


class DatosEnMemoria(DatosGateway):
    """`archivos` relaciona cada ruta con su contenido; una excepción se lanza al leerla."""

    def __init__(self, archivos: dict[str, dict[str, object] | str | Exception]) -> None:
        self.archivos = archivos

    def leer(self, ruta: str) -> dict[str, object]:
        contenido = self.archivos[ruta]
        if isinstance(contenido, Exception):
            raise contenido
        assert isinstance(contenido, dict)
        return contenido

    def leer_texto(self, ruta: str) -> str:
        contenido = self.archivos[ruta]
        assert isinstance(contenido, str)
        return contenido

    def existe(self, ruta: str) -> bool:
        return ruta in self.archivos

    def carpetas(self, ruta: str) -> list[str]:
        return sorted({r.removeprefix(f"{ruta}/").split("/")[0] for r in self.archivos if r.startswith(f"{ruta}/")})


class HtmlMarcado(HtmlGateway):
    def to_html(self, text: str, titulos_desde: int | None = None) -> str:
        return f"[{titulos_desde}] {text}"


def _curso(archivo: str) -> dict[str, object]:
    leccion = {
        "id": "l1",
        "slug": "uno",
        "title": "Uno",
        "type": "lesson",
        "duration": "5 min",
        "content_file": archivo,
    }
    return {
        "id": "c",
        "slug": "c",
        "title": "Curso",
        "subtitle": "S",
        "description_short": "D",
        "description_long": "D",
        "duration": "1 h",
        "level": "Inicial",
        "instructor_id": "ana",
        "sections": [{"id": "s", "title": "S", "chapters": [{"id": "ch", "title": "Ch", "items": [leccion]}]}],
    }


def _leccion(archivos: dict[str, dict[str, object] | str | Exception]) -> str:
    encontrada = DataService(DatosEnMemoria(archivos), HtmlMarcado()).get_leccion("c", "uno")
    assert encontrada is not None
    return str(getattr(encontrada[1], "content", ""))


def test_la_leccion_llega_convertida_y_con_los_titulos_desde_h2() -> None:
    archivos: dict[str, dict[str, object] | str | Exception] = {
        "core/instructores.yaml": dict(INSTRUCTORES),
        "core/cursos/c/curso.yaml": _curso("uno.md"),
        "core/cursos/c/lecciones/uno.md": "Texto",
    }
    assert _leccion(archivos) == "[2] Texto"


def test_una_leccion_sin_archivo_no_esta_disponible() -> None:
    archivos: dict[str, dict[str, object] | str | Exception] = {
        "core/instructores.yaml": dict(INSTRUCTORES),
        "core/cursos/c/curso.yaml": _curso("falta.md"),
    }
    encontrada = DataService(DatosEnMemoria(archivos), HtmlMarcado()).get_leccion("c", "uno")
    assert encontrada is not None
    assert not encontrada[1].disponible


def test_un_caso_ilegible_se_saltea_y_el_registro_no_lleva_su_contenido(caplog: pytest.LogCaptureFixture) -> None:
    datos = DatosEnMemoria({"core/casos/roto/caso.yaml": DatosIlegiblesError("dato que no debe registrarse")})
    with caplog.at_level(logging.ERROR):
        assert DataService(datos, HtmlMarcado()).get_casos() == []
    assert "slug=roto motivo=DatosIlegiblesError" in caplog.text
    assert "dato que no debe registrarse" not in caplog.text


def test_yaml_lee_un_archivo_y_uno_vacio(tmp_path: Path) -> None:
    (tmp_path / "a.yaml").write_text("clave: ñandú", encoding="utf-8")
    (tmp_path / "vacio.yaml").write_text("", encoding="utf-8")
    datos = YamlDatosGateway(tmp_path)
    assert datos.leer("a.yaml") == {"clave": "ñandú"}
    assert datos.leer("vacio.yaml") == {}
    assert datos.leer_texto("a.yaml") == "clave: ñandú"


def test_yaml_invalido_es_un_error_del_dominio(tmp_path: Path) -> None:
    (tmp_path / "a.yaml").write_text("clave: [1", encoding="utf-8")
    with pytest.raises(DatosIlegiblesError, match=r"a\.yaml"):
        YamlDatosGateway(tmp_path).leer("a.yaml")


def test_yaml_lista_solo_carpetas_y_en_orden(tmp_path: Path) -> None:
    for nombre in ("b", "a"):
        (tmp_path / "core" / nombre).mkdir(parents=True)
    (tmp_path / "core" / "suelto.yaml").write_text("", encoding="utf-8")
    datos = YamlDatosGateway(tmp_path)
    assert datos.carpetas("core") == ["a", "b"]
    assert datos.carpetas("no-existe") == []
    assert datos.existe("core/a")
    assert not datos.existe("core/c")
