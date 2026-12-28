"""tests/unit/test_comprobar_despliegue.py — Comprobaciones del despliegue en el servidor."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import threading
from collections.abc import Callable, Generator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from src.infrastructure.cli.comprobar_despliegue import META_NOINDEX, NAVEGADOR, OBLIGATORIOS, main
from src.infrastructure.settings.config import config

SHA = "e215c01361aa000a78f0821ea5ba8c5119273d18"
Servir = Callable[..., tuple[str, list[str]]]


@pytest.fixture
def servir() -> Generator[Servir, None, None]:
    """Servidor local con el estado y las cabeceras pedidos; anota el User-Agent de cada visita."""
    servidores: list[HTTPServer] = []

    def _servir(estado: int = 200, **cabeceras: str) -> tuple[str, list[str]]:
        visitas: list[str] = []

        class Manejador(BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802  # nombre que exige http.server
                visitas.append(self.headers["User-Agent"])
                self.send_response(estado)
                for nombre, valor in cabeceras.items():
                    self.send_header(nombre.replace("_", "-"), valor)
                self.end_headers()

            def log_message(self, format: str, *args: object) -> None:
                """Sin registro en la salida de los tests."""

        servidor = HTTPServer(("127.0.0.1", 0), Manejador)
        servidores.append(servidor)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        return f"http://127.0.0.1:{servidor.server_port}/", visitas

    yield _servir
    for servidor in servidores:
        servidor.shutdown()
        servidor.server_close()


@pytest.mark.parametrize("largo", [7, 8, 40])
def test_salud_exige_200_y_el_commit(servir: Servir, largo: int) -> None:
    """git abrevia con más letras a medida que crece el repositorio."""
    url, _ = servir(x_commit_sha=SHA[:largo])
    assert main(["salud", url, SHA]) == 0
    assert main(["salud", url, "a" * 40]) == 2


@pytest.mark.parametrize("cabecera", ["", "dev", SHA[:6], SHA[:7] + "f"])
def test_salud_no_acepta_un_commit_dudoso(servir: Servir, cabecera: str) -> None:
    url, _ = servir(x_commit_sha=cabecera)
    assert main(["salud", url, SHA]) == 2


def test_salud_falla_con_error_http_o_sin_servicio(servir: Servir, capsys: pytest.CaptureFixture[str]) -> None:
    url, _ = servir(estado=503)
    assert main(["salud", url, SHA]) == 1
    assert "HTTP_ERROR: 503" in capsys.readouterr().out
    url, _ = servir(estado=204)
    assert main(["salud", url, SHA]) == 1
    assert main(["salud", "http://127.0.0.1:1/", SHA]) == 1


def test_humo_visita_como_navegador_y_avisa_sin_fallar(servir: Servir, capsys: pytest.CaptureFixture[str]) -> None:
    url, visitas = servir(x_robots_tag="noindex, nofollow")
    assert main(["humo", url, "true"]) == 0
    assert visitas == [NAVEGADOR]
    assert "AVISO" not in capsys.readouterr().out

    url, _ = servir()
    assert main(["humo", url, "true"]) == 0
    assert "no contiene noindex" in capsys.readouterr().out
    assert main(["humo", "http://127.0.0.1:1/", "false"]) == 0
    assert "AVISO" in capsys.readouterr().out


def _generar(raiz: Path, inicio: str) -> None:
    for ruta in OBLIGATORIOS:
        (raiz / ruta).parent.mkdir(parents=True, exist_ok=True)
        (raiz / ruta).write_text(inicio, encoding="utf-8")


def test_sitio_exige_archivos_url_base_y_noindex_segun_el_ambiente(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(config, "BASE_URL", "https://sitio.example.test/")
    raiz = str(tmp_path)
    assert main(["sitio", raiz, "false"]) == 1

    _generar(tmp_path, "sin la URL")
    assert main(["sitio", raiz, "false"]) == 1

    _generar(tmp_path, "https://sitio.example.test")
    assert main(["sitio", raiz, "false"]) == 0
    assert main(["sitio", raiz, "true"]) == 1

    _generar(tmp_path, f"https://sitio.example.test {META_NOINDEX}")
    assert main(["sitio", raiz, "true"]) == 0
    assert main(["sitio", raiz, "false"]) == 1


def test_importar_la_aplicacion() -> None:
    assert main(["importar"]) == 0


@pytest.mark.parametrize("argumentos", [[], ["otra"], ["salud", "http://127.0.0.1/"]])
def test_uso_incorrecto(argumentos: list[str]) -> None:
    assert main(argumentos) == 64
