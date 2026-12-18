"""tests/unit/test_accessibility_fase1.py — Tests de Ergonomía y Accesibilidad - Fase 1 (Issue #39)."""

from html.parser import HTMLParser
from pathlib import Path


class _TagCollector(HTMLParser):
    """Recolector de etiquetas y atributos HTML basado en la biblioteca estándar."""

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


def test_formulario_contacto_partial_semantic_attributes() -> None:
    """Valida atributos semánticos y de accesibilidad en templates/sitio/partials/formulario_contacto.html."""
    elements = _get_elements("templates/sitio/partials/formulario_contacto.html")

    inputs_by_id = {attrs.get("id"): attrs for tag, attrs in elements if tag == "input"}

    # Teléfono
    phone = inputs_by_id.get("fc-telefono")
    assert phone is not None
    assert phone.get("type") == "tel"
    assert phone.get("inputmode") == "tel"
    assert phone.get("autocomplete") == "tel"
    assert phone.get("aria-describedby") == "fc-telefono-helper"

    # Nombre
    name = inputs_by_id.get("fc-nombre")
    assert name is not None
    assert name.get("autocomplete") == "name"

    # Email
    email = inputs_by_id.get("fc-email")
    assert email is not None
    assert email.get("type") == "email"
    assert email.get("autocomplete") == "email"

    # Submit button
    submits = [attrs for tag, attrs in elements if tag == "button" and attrs.get("type") == "submit"]
    assert len(submits) > 0
    classes = submits[0].get("class", "").split()
    assert "tw:min-h-[48px]" in classes
    assert "tw:touch-manipulation" in classes


def test_single_step_contact_form_accessibility() -> None:
    """Valida touch target y semántica en single_step_contact_form.html."""
    elements = _get_elements("templates/sitio/partials/components/single_step_contact_form.html")

    inputs_by_id = {attrs.get("id"): attrs for tag, attrs in elements if tag == "input"}
    phone = inputs_by_id.get("landing-telefono")
    assert phone is not None
    assert phone.get("type") == "tel"
    assert phone.get("inputmode") == "tel"
    assert phone.get("autocomplete") == "tel"
    assert phone.get("aria-describedby") == "landing-telefono-helper"

    submits = [attrs for tag, attrs in elements if tag == "button" and attrs.get("type") == "submit"]
    assert len(submits) > 0
    classes = submits[0].get("class", "").split()
    assert "tw:min-h-[48px]" in classes
    assert "tw:touch-manipulation" in classes


def test_contact_form_modal_accessibility() -> None:
    """Valida semántica y touch targets en contact_form.html."""
    elements = _get_elements("templates/sitio/partials/components/contact_form.html")

    tel_inputs = [attrs for tag, attrs in elements if tag == "input" and attrs.get("type") == "tel"]
    assert len(tel_inputs) > 0
    assert tel_inputs[0].get("inputmode") == "tel"
    assert tel_inputs[0].get("autocomplete") == "tel"

    email_inputs = [attrs for tag, attrs in elements if tag == "input" and attrs.get("type") == "email"]
    assert len(email_inputs) > 0
    assert email_inputs[0].get("autocomplete") == "email"

    wizard_btns = [attrs for tag, attrs in elements if tag == "button" and "c-contact__btn" in attrs.get("class", "")]
    assert len(wizard_btns) >= 2
    for btn in wizard_btns:
        classes = btn.get("class", "").split()
        assert "tw:min-h-[48px]" in classes
        assert "tw:touch-manipulation" in classes


def test_landing_pages_forms_accessibility() -> None:
    """Valida inputs y submit buttons de formularios en landing pages."""
    landings = [
        "templates/sitio/landings/calidad_energia.html",
        "templates/sitio/landings/obras_montaje.html",
        "templates/sitio/landings/planos_electricos.html",
    ]

    for landing in landings:
        elements = _get_elements(landing)
        submits = [attrs for tag, attrs in elements if tag == "button" and attrs.get("type") == "submit"]
        assert len(submits) > 0, f"Submit button not found in {landing}"
        classes = submits[0].get("class", "").split()
        assert "tw:min-h-[48px]" in classes, f"min-h-[48px] missing in submit button of {landing}"

        tel_inputs = [attrs for tag, attrs in elements if tag == "input" and attrs.get("type") == "tel"]
        assert len(tel_inputs) > 0, f"type=tel missing in {landing}"
        assert tel_inputs[0].get("inputmode") == "tel", f"inputmode=tel missing in {landing}"
        assert tel_inputs[0].get("autocomplete") == "tel", f"autocomplete=tel missing in {landing}"


def test_mobile_dock_and_fab_touch_targets() -> None:
    """Valida área táctil mínima de 48px en dock y WhatsApp FAB."""
    dock_elements = _get_elements("templates/sitio/partials/components/dock.html")
    dock_links = [attrs for tag, attrs in dock_elements if tag == "a"]
    assert len(dock_links) > 0
    for link in dock_links:
        classes = link.get("class", "").split()
        assert "tw:min-h-[48px]" in classes
        assert "tw:min-w-[48px]" in classes

    fab_elements = _get_elements("templates/sitio/partials/components/whatsapp_fab.html")
    fab_links = [attrs for tag, attrs in fab_elements if tag == "a" and "c-whatsapp-fab" in attrs.get("class", "")]
    assert len(fab_links) > 0
    classes = fab_links[0].get("class", "").split()
    assert "tw:min-h-[48px]" in classes
    assert "tw:min-w-[48px]" in classes


def test_whatsapp_cta_touch_targets() -> None:
    """Valida que los botones y enlaces CTA de WhatsApp tengan área táctil >= 48px."""
    templates = [
        "templates/sitio/landings/calidad_energia.html",
        "templates/sitio/landings/obras_montaje.html",
        "templates/sitio/landings/planos_electricos.html",
    ]
    for rel_path in templates:
        elements = _get_elements(rel_path)
        ctas = [attrs for tag, attrs in elements if tag == "a" and "data-cta" in attrs]
        assert len(ctas) > 0, f"No CTAs with data-cta in {rel_path}"
        for cta in ctas:
            classes = cta.get("class", "").split()
            assert "tw:min-h-[48px]" in classes, f"min-h-[48px] missing in CTA {cta.get('href')} in {rel_path}"
            assert "tw:touch-manipulation" in classes, (
                f"touch-manipulation missing in CTA {cta.get('href')} in {rel_path}"
            )


def test_critical_css_has_focus_visible_rule() -> None:
    """Verifica la presencia de directivas de foco visible en el CSS crítico."""
    critical_css = Path(__file__).resolve().parent.parent.parent / "static/css/src/critical.css"
    content = critical_css.read_text(encoding="utf-8")
    assert ":focus-visible" in content
    assert "outline" in content
    assert "ring" in content or "box-shadow" in content or "outline-offset" in content
