"""tests/unit/test_sin_nombres_clientes.py — Ningún nombre de cliente en lo que se publica (#258).

La lista vive fuera del repositorio: ``DATAMAQ_NOMBRES_CLIENTES`` apunta a un JSON
``{"nombres": {"<regex>": "<reemplazo>"}, "excepciones": ["<texto permitido>"]}``.
Sin la variable el control se saltea. Al fallar informa solo rutas: los logs de CI pueden ser
públicos, así que no se imprime ni el nombre ni la expresión.

Pendiente para el repositorio público: cargar la lista como secret y pasarla al CI. Los PR de
forks no reciben secrets, y ahí el control se saltea.
"""

import json
import os
import re
import subprocess
from pathlib import Path
from typing import cast

import pytest

VARIABLE = "DATAMAQ_NOMBRES_CLIENTES"
CARPETAS = ("data", "templates", "static", "tests")
REPO = Path(__file__).resolve().parents[2]


def cargar(lista: Path) -> "tuple[re.Pattern[str], list[str]]":
    """Lee el JSON privado. Los errores no repiten su contenido."""
    try:
        datos = cast("dict[str, object]", json.loads(lista.read_text(encoding="utf-8")))
        nombres = cast("dict[str, str]", datos["nombres"])
        excepciones = cast("list[str]", datos.get("excepciones", []))
        if not nombres:
            raise ValueError
        patron = re.compile("|".join(nombres), re.IGNORECASE)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, re.error):
        raise ValueError(f"{VARIABLE}: no se pudo leer la lista de nombres") from None
    return patron, excepciones


def rutas_con_nombres(
    raiz: Path, rutas: "list[str]", patron: "re.Pattern[str]", excepciones: "list[str]"
) -> "list[str]":
    """Rutas con un nombre en el contenido o en la propia ruta, con el nombre tapado."""
    halladas: list[str] = []
    for ruta in rutas:
        archivo = raiz / ruta
        texto = ""
        if archivo.is_file():
            try:
                texto = archivo.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                pass  # binario: se controla solo la ruta
        for excepcion in excepciones:
            texto = texto.replace(excepcion, "")
        if patron.search(texto) or patron.search(ruta):
            halladas.append(patron.sub("***", ruta))
    return halladas


def versionadas(raiz: Path) -> "list[str]":
    """Archivos que git publicaría de las carpetas controladas (quedan fuera los ignorados)."""
    orden = ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *CARPETAS]
    salida = subprocess.run(orden, cwd=raiz, check=True, capture_output=True, text=True).stdout  # noqa: S603
    return [ruta for ruta in salida.split("\0") if ruta]


def test_sin_nombres_de_clientes() -> None:
    lista = os.environ.get(VARIABLE)
    if not lista:
        pytest.skip(f"sin {VARIABLE}: no se controlan los nombres de clientes")
    patron, excepciones = cargar(Path(lista).expanduser())
    halladas = rutas_con_nombres(REPO, versionadas(REPO), patron, excepciones)
    if halladas:
        pytest.fail("Hay nombres de clientes en:\n" + "\n".join(halladas), pytrace=False)


# --- El control en sí, con nombres ficticios: corre aunque no haya lista privada ---
def _lista(carpeta: Path, contenido: str) -> Path:
    archivo = carpeta / "lista.json"
    archivo.write_text(contenido, encoding="utf-8")
    return archivo


def test_detecta_contenido_y_ruta_sin_mostrar_el_nombre(tmp_path: Path) -> None:
    (tmp_path / "limpio.md").write_text("Usuario ZzFicticioDev", encoding="utf-8")
    (tmp_path / "sucio.md").write_text("Caso de ZZFICTICIO", encoding="utf-8")
    (tmp_path / "zzficticio.bin").write_bytes(b"\xff\xfe")
    patron, excepciones = cargar(
        _lista(tmp_path, '{"nombres": {"zzficticio": "Planta"}, "excepciones": ["ZzFicticioDev"]}')
    )

    halladas = rutas_con_nombres(tmp_path, ["limpio.md", "sucio.md", "zzficticio.bin"], patron, excepciones)

    assert halladas == ["sucio.md", "***.bin"]


@pytest.mark.parametrize("contenido", ["no es json", "{}", '{"nombres": {}}', '{"nombres": {"zzficticio(": "x"}}'])
def test_lista_invalida_falla_sin_repetir_su_contenido(tmp_path: Path, contenido: str) -> None:
    with pytest.raises(ValueError, match="no se pudo leer") as error:
        cargar(_lista(tmp_path, contenido))
    assert "zzficticio" not in str(error.value)
