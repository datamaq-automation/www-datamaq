"""tests/e2e/navegador/test_paginas.py — Accesibilidad (axe) y reflow de las páginas representativas (#282)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

import base64

import pytest

from tests.e2e.navegador.conftest import AbrirPagina, violaciones_de_axe

# Una página por tipo de plantilla.
PAGINAS = {
    "home": "/",
    "contacto": "/contact",
    "landing": "/landing/factor-potencia",
    "landing_formulario": "/landing/adquisicion-datos-produccion",
    "landing_tabla": "/landing/planos-electricos",
    "industria": "/industria/grafica",
    "zona": "/buenos-aires/campana/campana",
    "planes": "/planes",
    "guia_con_tabla": "/guias/medir-oee-real-sin-tocar-el-plc",
    "leccion_con_formulas": "/cursos/lenguajes-electronicos-basico/valor-absoluto-funciones-polinomicas",
    "leccion_con_rutas": "/cursos/ia-mcp-skills-productividad/configuracion-practica-claude-gemini-chatgpt",
    "listado_guias": "/guias",
    "listado_cursos": "/cursos",
    "listado_casos": "/casos",
    "guia": "/guias/detectar-potencia-contratada-de-mas",
    "curso": "/cursos/entende-tu-factura-energia",
    "leccion": "/cursos/entende-tu-factura-energia/que-se-paga-en-tu-factura",
    "cuestionario": "/cursos/lenguajes-electronicos-basico/cuestionario-fundamentos-programacion",
}
ANCHOS = [320, 390, 1366]

# Deuda conocida: (página, regla) -> Issue que la corrige. Al corregirla el test exige borrarla de acá,
# así la lista solo puede achicarse.
CONOCIDAS: dict[tuple[str, str], str] = {}


@pytest.mark.parametrize("pagina", PAGINAS)
def test_sin_violaciones_de_axe_ni_desborde(abrir: AbrirPagina, pagina: str) -> None:
    encontradas: dict[str, list[object]] = {}
    for ancho in ANCHOS:
        vista = abrir(PAGINAS[pagina], ancho)
        desborde = vista.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        if desborde > 0:
            encontradas.setdefault("desborde", []).append((ancho, f"{desborde} px"))
        for regla, (nodos, ejemplo) in violaciones_de_axe(vista).items():
            encontradas.setdefault(regla, []).append((ancho, nodos, ejemplo))

    conocidas = {regla for (p, regla) in CONOCIDAS if p == pagina}
    nuevas = {regla: donde for regla, donde in encontradas.items() if regla not in conocidas}
    assert nuevas == {}, f"Problemas nuevos en {PAGINAS[pagina]}"
    corregidas = conocidas - set(encontradas)
    assert not corregidas, f"Ya no aparecen: borralas de CONOCIDAS: {sorted(corregidas)}"


# axe no decide el contraste sobre un degradado. Estos textos se comparan con los píxeles de su fondo.
TEXTOS_SOBRE_DEGRADADO = {
    "/": [
        ".c-home-footer__nav-title",
        ".c-home-footer__note",
        ".c-home-footer__note span",
        ".c-home-caso-card__location",
        ".c-contact__helper",
    ],
    "/guias/armonicos-variadores-frecuencia-diagnostico": [".c-curso-detail__body a"],
    "/cursos/electronica-industrial-inicial": [".c-curriculum-seccion__desc"],
}

COLOR_DEL_TEXTO = """(elemento) => {
    const pincel = document.createElement('canvas').getContext('2d');
    pincel.fillStyle = getComputedStyle(elemento).color;
    pincel.fillRect(0, 0, 1, 1);
    const [r, g, b, a] = pincel.getImageData(0, 0, 1, 1).data;
    let alfa = a / 255;
    for (let e = elemento; e; e = e.parentElement) alfa *= parseFloat(getComputedStyle(e).opacity);
    return [r, g, b, alfa];
}"""

SIN_TEXTO = """
* { color: transparent !important; text-decoration-color: transparent !important; transition: none !important; }
svg { visibility: hidden !important; }
.c-flotantes, .c-home-dock, .c-home-header { display: none !important; }
"""

# Percentil 1: el peor fondo que ocupa algo más que un píxel suelto.
PEOR_CONTRASTE = """async ([captura, texto]) => {
    const imagen = new Image();
    imagen.src = 'data:image/png;base64,' + captura;
    await imagen.decode();
    const lienzo = new OffscreenCanvas(imagen.width, imagen.height).getContext('2d');
    lienzo.drawImage(imagen, 0, 0);
    const fondo = lienzo.getImageData(0, 0, imagen.width, imagen.height).data;
    const luminancia = (c) => [0.2126, 0.7152, 0.0722].reduce((suma, peso, i) => {
        const v = c[i] / 255;
        return suma + peso * (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
    }, 0);
    const razones = [];
    for (let i = 0; i < fondo.length; i += 4) {
        const pixel = [fondo[i], fondo[i + 1], fondo[i + 2]];
        const mezcla = pixel.map((v, k) => texto[k] * texto[3] + v * (1 - texto[3]));
        const [a, b] = [luminancia(mezcla), luminancia(pixel)];
        razones.push((Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05));
    }
    razones.sort((a, b) => a - b);
    return razones[Math.floor(razones.length * 0.01)];
}"""


@pytest.mark.parametrize("ruta", TEXTOS_SOBRE_DEGRADADO)
def test_contraste_de_los_textos_sobre_degradado(abrir: AbrirPagina, ruta: str) -> None:
    vista = abrir(ruta, 390)
    elementos = {s: vista.locator(s).locator("visible=true").first for s in TEXTOS_SOBRE_DEGRADADO[ruta]}
    colores = {s: e.evaluate(COLOR_DEL_TEXTO) for s, e in elementos.items()}
    vista.add_style_tag(content=SIN_TEXTO)
    medido: dict[str, float] = {}
    for selector, elemento in elementos.items():
        captura = base64.b64encode(elemento.screenshot()).decode()
        medido[selector] = round(vista.evaluate(PEOR_CONTRASTE, [captura, colores[selector]]), 2)
    assert {s: r for s, r in medido.items() if r < 4.5} == {}
