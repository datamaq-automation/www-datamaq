"""tests/unit/test_accessibility_fase2.py — Tests de Accesibilidad y Ergonomía - Fase 2 (Issue #39)."""

from html.parser import HTMLParser
from pathlib import Path


class _TagCollector(HTMLParser):
    """Recolector de etiquetas y atributos HTML basado en html.parser estándar."""

    def __init__(self) -> None:
        super().__init__()
        self.elements: list[tuple[str, dict[str, str]]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_dict = {k: v or "" for k, v in attrs}
        self.elements.append((tag, attrs_dict))


def _get_elements(rel_path: str) -> list[tuple[str, dict[str, str]]]:
    full_path = Path(__file__).resolve().parent.parent.parent / rel_path
    content = full_path.read_text(encoding="utf-8")
    parser = _TagCollector()
    parser.feed(content)
    return parser.elements


def test_faq_item_partial_accessibility_attributes() -> None:
    """Valida atributos ARIA en macro faq_item."""
    elements = _get_elements("templates/sitio/partials/components/faq_item.html")

    summaries = [tag_attrs for tag, tag_attrs in elements if tag == "summary"]
    assert len(summaries) > 0
    summary = summaries[0]
    assert "aria-expanded" in summary
    assert "aria-controls" in summary
    assert "id" in summary

    panels = [tag_attrs for tag, tag_attrs in elements if tag in ("p", "div") and tag_attrs.get("role") == "region"]
    assert len(panels) > 0
    panel = panels[0]
    assert "id" in panel
    assert "aria-labelledby" in panel


def test_faq_partial_accordion_accessibility() -> None:
    """Valida atributos ARIA en el partial general faq.html."""
    elements = _get_elements("templates/sitio/partials/faq.html")

    summaries = [tag_attrs for tag, tag_attrs in elements if tag == "summary"]
    assert len(summaries) > 0
    for summary in summaries:
        assert "aria-expanded" in summary
        assert "aria-controls" in summary
        assert "id" in summary

    panels = [tag_attrs for tag, tag_attrs in elements if tag == "div" and tag_attrs.get("role") == "region"]
    assert len(panels) > 0
    for panel in panels:
        assert "id" in panel
        assert "aria-labelledby" in panel


def test_landing_pages_faq_accordions_aria() -> None:
    """Valida atributos ARIA en los acordeones de FAQ de las landing pages."""
    landings = [
        "templates/sitio/landings/calidad_energia.html",
        "templates/sitio/landings/obras_montaje.html",
        "templates/sitio/landings/telemetria_industrial.html",
        "templates/sitio/landings/planos_electricos.html",
    ]

    for landing in landings:
        elements = _get_elements(landing)
        summaries = [
            tag_attrs for tag, tag_attrs in elements if tag == "summary" and "faq-trigger" in tag_attrs.get("id", "")
        ]
        assert len(summaries) > 0, f"No FAQ summaries found in {landing}"

        for s in summaries:
            assert s.get("aria-expanded") in ("true", "false"), f"aria-expanded invalid in {landing}"
            assert s.get("aria-controls"), f"aria-controls missing in {landing}"
            assert s.get("id"), f"id missing in summary in {landing}"

        panels = [tag_attrs for tag, tag_attrs in elements if tag == "div" and tag_attrs.get("role") == "region"]
        assert len(panels) > 0, f"No FAQ panels with role=region found in {landing}"
        for p in panels:
            assert p.get("id"), f"panel id missing in {landing}"
            assert p.get("aria-labelledby"), f"aria-labelledby missing in {landing}"


def test_img_tags_have_explicit_dimensions_and_non_empty_alt() -> None:
    """Valida que todas las etiquetas img posean width, height y alt no vacío (CLS = 0)."""
    templates_with_img = [
        "templates/sitio/cursos/detail.html",
        "templates/sitio/cursos/list.html",
        "templates/sitio/cursos/instructor.html",
        "templates/sitio/partials/components/hero.html",
        "templates/sitio/partials/components/profile.html",
        "templates/sitio/landings/calidad_energia.html",
        "templates/sitio/landings/obras_montaje.html",
        "templates/sitio/landings/telemetria_industrial.html",
        "templates/sitio/landings/planos_electricos.html",
    ]

    generic_alts = {"img", "imagen", "foto", "image", "diagrama"}

    for template_path in templates_with_img:
        elements = _get_elements(template_path)
        imgs = [tag_attrs for tag, tag_attrs in elements if tag == "img"]
        assert len(imgs) > 0, f"No img tags found in {template_path}"

        for img in imgs:
            alt = img.get("alt", "").strip()
            assert alt, f"Empty alt attribute in {template_path}: {img}"
            assert alt.lower() not in generic_alts, f"Generic alt '{alt}' in {template_path}"

            # CLS dimensions: deben estar definidos width y height
            assert "width" in img, f"width missing in {template_path}: {img}"
            assert "height" in img, f"height missing in {template_path}: {img}"
            assert img.get("width"), f"empty width in {template_path}: {img}"
            assert img.get("height"), f"empty height in {template_path}: {img}"


def test_app_js_exports_faq_accordions() -> None:
    """Verifica que app.js contenga la función initFaqAccordions para actualizar aria-expanded."""
    app_js_path = Path(__file__).resolve().parent.parent.parent / "static/js/app.js"
    content = app_js_path.read_text(encoding="utf-8")
    assert "initFaqAccordions" in content
    assert "aria-expanded" in content
    assert "toggle" in content
