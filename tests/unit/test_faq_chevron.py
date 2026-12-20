"""tests/unit/test_faq_chevron.py — El chevron de las FAQ de las landings gira al abrirse (#262).

Con el prefijo ``tw:`` de Tailwind v4 el prefijo va primero (``tw:group-open:rotate-180``). La forma
``group-open:tw:rotate-180`` no genera ninguna regla: el chevron quedaba quieto con la FAQ abierta.
"""

from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TEMPLATES = REPO_ROOT / "templates"


def test_ninguna_plantilla_escribe_group_open_con_el_prefijo_al_final() -> None:
    """Una variante con el prefijo en el lugar equivocado no genera CSS y falla en silencio."""
    infractoras = [
        str(ruta.relative_to(REPO_ROOT))
        for ruta in TEMPLATES.rglob("*.html")
        if "group-open:tw:" in ruta.read_text(encoding="utf-8")
    ]
    assert infractoras == []


def test_el_css_compilado_gira_el_chevron_con_la_faq_abierta() -> None:
    css = (REPO_ROOT / "static/css/index.css").read_text(encoding="utf-8")
    assert "group-open\\:rotate-180" in css
    assert "rotate:180deg" in css


def test_las_landings_usan_la_variante_valida() -> None:
    landings = sorted((TEMPLATES / "sitio" / "landings").glob("*.html"))
    con_chevron = [r for r in landings if "chevron-down" in r.read_text(encoding="utf-8")]
    assert con_chevron, "se esperaba al menos una landing con FAQ"
    for ruta in con_chevron:
        assert "tw:group-open:rotate-180" in ruta.read_text(encoding="utf-8"), ruta.name
