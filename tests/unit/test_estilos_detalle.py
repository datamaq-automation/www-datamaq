"""tests/unit/test_estilos_detalle.py — El detalle de guías y casos tiene estilos en el CSS que se sirve (#258)."""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def test_clases_de_maquetacion_del_detalle_estan_definidas() -> None:
    plantillas = [REPO / "templates/sitio/guias/detail.html", REPO / "templates/sitio/casos/detail.html"]
    usadas = {
        clase for p in plantillas for clase in re.findall(r"c-curso-detail__[a-z]+", p.read_text(encoding="utf-8"))
    }
    css = (REPO / "static/css/index.css").read_text(encoding="utf-8")

    assert usadas
    assert sorted(c for c in usadas if f".{c}" not in css) == []
