"""tests/unit/test_tokens_css.py — Todo token usado con var() existe (#279, #283).

Una variable inexistente no da error: el navegador descarta la declaración entera. Así perdió su fondo
el botón principal del formulario.
"""
# SPDX-License-Identifier: AGPL-3.0-or-later

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _reglas_fuera_de_capa(css: str) -> list[str]:
    """Selectores fuera de toda capa. Se admite :root, porque las variables no compiten con ninguna regla."""
    limpio = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    sueltas: list[str] = []
    nivel, inicio = 0, 0
    for i, caracter in enumerate(limpio):
        if caracter == "{":
            selector = limpio[inicio:i].rsplit(";", 1)[-1].strip()
            if nivel == 0 and not selector.startswith(("@layer", "@theme", ":root", "@font-face", "@keyframes")):
                sueltas.append(selector)
            nivel += 1
        elif caracter == "}":
            nivel -= 1
            inicio = i + 1
    return sueltas


def test_todo_el_css_propio_esta_en_una_capa() -> None:
    """Fuera de una capa le gana a las utilidades: `tw:hidden` dejó de ocultar un botón por esto."""
    carpeta = ROOT / "static/css"
    entrada = (carpeta / "src/input.css").read_text(encoding="utf-8")
    for hoja in carpeta.glob("*.css"):
        if hoja.name not in ("index.css", "asistente.css", "chat.css"):
            assert f'@import "../{hoja.name}" layer(components);' in entrada
    for nombre in ("src/input.css", "src/critical.css", "src/tokens.css", "asistente.css", "chat.css"):
        assert _reglas_fuera_de_capa((carpeta / nombre).read_text(encoding="utf-8")) == [], nombre


def test_no_quedan_tokens_sin_uso() -> None:
    tokens = (ROOT / "static/css/src/tokens.css").read_text(encoding="utf-8")
    consumidores = [
        *(p for p in (ROOT / "static/css").rglob("*.css") if p.name != "index.css"),
        *(p for p in (ROOT / "templates").rglob("*.html") if p.name != "critical_css.html"),
        *(ROOT / "static/js").rglob("*.js"),
    ]
    usados = set(re.findall(r"--[\w-]+(?![\w-]|\s*:)", "".join(p.read_text(encoding="utf-8") for p in consumidores)))
    definidos = re.findall(r"^\s*(--[\w-]+)\s*:", tokens, re.M)
    assert [t for t in definidos if t not in usados] == []


def test_no_vuelven_los_atributos_de_vue() -> None:
    """Con ellos el estilo dependía de un atributo invisible: sin él, un título se veía como texto común."""
    con_atributo = [p.name for p in (ROOT / "templates").rglob("*.html") if "data-v-" in p.read_text(encoding="utf-8")]
    assert con_atributo == []


def test_no_se_usan_tokens_sin_definir() -> None:
    fuentes = [*(ROOT / "static/css").rglob("*.css"), *(ROOT / "templates").rglob("*.html")]
    textos = {f.relative_to(ROOT).as_posix(): f.read_text(encoding="utf-8") for f in fuentes}
    definidos = {token for texto in textos.values() for token in re.findall(r"(--[\w-]+)\s*:", texto)}
    for modulo in (ROOT / "static/js").rglob("*.js"):
        definidos |= set(re.findall(r"setProperty\(['\"](--[\w-]+)", modulo.read_text(encoding="utf-8")))
    # Con valor de respaldo, `var(--x, ...)`, la ausencia está prevista.
    faltan = {(f, token) for f, texto in textos.items() for token in re.findall(r"var\((--[\w-]+)\s*\)", texto)}
    assert sorted((f, token) for f, token in faltan if token not in definidos) == []


def test_las_clases_de_color_de_marca_tienen_css() -> None:
    """Eran 447 usos sin efecto: tarjetas transparentes y texto secundario en blanco (#283)."""
    css = (ROOT / "static/css/index.css").read_text(encoding="utf-8").replace("\\", "")
    fuentes = [*(ROOT / "templates").rglob("*.html"), *(ROOT / "static/js").rglob("*.js")]
    clases = {
        clase
        for fuente in fuentes
        for clase in re.findall(r"tw:(?:[a-z-]+:)*(?:bg|text|border)-dm-[a-z0-9-]+", fuente.read_text(encoding="utf-8"))
    }
    assert len(clases) > 10
    assert sorted(c for c in clases if not re.search(re.escape(f".{c}") + r"[^\w-]", css)) == []
