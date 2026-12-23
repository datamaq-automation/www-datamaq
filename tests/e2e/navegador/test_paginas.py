"""tests/e2e/navegador/test_paginas.py — Accesibilidad (axe) y reflow de las páginas representativas (#282)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from pathlib import Path

import pytest

from tests.e2e.navegador.conftest import AbrirPagina

AXE = Path(__file__).resolve().parents[3] / "node_modules" / "axe-core" / "axe.min.js"
REFLOW = "datamaq-automation/0-datamaq-orquestador#278"
SEMANTICA = "datamaq-automation/0-datamaq-orquestador#280"

# Una página por tipo de plantilla.
PAGINAS = {
    "home": "/",
    "contacto": "/contact",
    "landing": "/landing/factor-potencia",
    "industria": "/industria/grafica",
    "guia": "/guias/detectar-potencia-contratada-de-mas",
    "curso": "/cursos/entende-tu-factura-energia",
    "leccion": "/cursos/entende-tu-factura-energia/que-se-paga-en-tu-factura",
}
ANCHOS = [320, 390, 1366]

# Deuda conocida: (página, regla) -> Issue que la corrige. Al corregirla el test exige borrarla de acá,
# así la lista solo puede achicarse.
CONOCIDAS: dict[tuple[str, str], str] = {
    **{(pagina, "desborde"): REFLOW for pagina in PAGINAS},
    ("home", "scrollable-region-focusable"): SEMANTICA,
    ("home", "target-size"): SEMANTICA,
    ("industria", "heading-order"): SEMANTICA,
    ("industria", "target-size"): SEMANTICA,
    ("curso", "landmark-main-is-top-level"): SEMANTICA,
    ("curso", "landmark-no-duplicate-main"): SEMANTICA,
    ("curso", "landmark-unique"): SEMANTICA,
    ("leccion", "heading-order"): SEMANTICA,
    ("leccion", "landmark-main-is-top-level"): SEMANTICA,
    ("leccion", "landmark-no-duplicate-main"): SEMANTICA,
    ("leccion", "landmark-unique"): SEMANTICA,
}

BUSCAR_VIOLACIONES = """async () => {
    const r = await axe.run(document, {
        runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'],
        resultTypes: ['violations'],
    });
    return r.violations.map((v) => [v.id, v.nodes.length, v.nodes[0].target.join(' ')]);
}"""


@pytest.mark.parametrize("pagina", PAGINAS)
def test_sin_violaciones_de_axe_ni_desborde(abrir: AbrirPagina, pagina: str) -> None:
    encontradas: dict[str, list[object]] = {}
    for ancho in ANCHOS:
        vista = abrir(PAGINAS[pagina], ancho)
        desborde = vista.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        if desborde > 0:
            encontradas.setdefault("desborde", []).append((ancho, f"{desborde} px"))
        vista.evaluate(AXE.read_text(encoding="utf-8"))
        for regla, nodos, ejemplo in vista.evaluate(BUSCAR_VIOLACIONES):
            encontradas.setdefault(regla, []).append((ancho, nodos, ejemplo))

    conocidas = {regla for (p, regla) in CONOCIDAS if p == pagina}
    nuevas = {regla: donde for regla, donde in encontradas.items() if regla not in conocidas}
    assert nuevas == {}, f"Problemas nuevos en {PAGINAS[pagina]}"
    corregidas = conocidas - set(encontradas)
    assert not corregidas, f"Ya no aparecen: borralas de CONOCIDAS: {sorted(corregidas)}"
