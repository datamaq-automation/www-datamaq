"""tests/unit/test_planes_checkout_href.py — CTA de planes sin checkout de pago.

El modelo vigente (specs/saas-gratuito-consultoria.md) no tiene checkout online:
todos los planes salen por WhatsApp o, sin teléfono, por /contact.
"""

from typing import Any

from src.application.content.dtos.content_dto import TelemetryPlanModel
from src.infrastructure.plantillas.motor import obtener_entorno


def _render_planes(tiers: list[TelemetryPlanModel], phone: str | None = "541100000000") -> str:
    template = obtener_entorno().get_template("partials/components/planes.html")
    data: dict[str, Any] = {
        "eyebrow": "Planes",
        "title": "Planes",
        "subtitle": "Subtitulo",
        "plans": tiers,
    }
    modulo: Any = template.module
    return str(modulo.planes(data, phone, show_header=False))


def _plan_base(**overrides: Any) -> TelemetryPlanModel:
    base: dict[str, Any] = {
        "id": "plan-test",
        "name": "Plan de Prueba",
        "badge": None,
        "price": "$5000",
        "tagline": "Tagline",
        "featured": False,
        "features": ["Feature 1"],
        "cta_label": "Suscribirme",
        "cta_whatsapp_text": "Hola",
    }
    base.update(overrides)
    return TelemetryPlanModel(**base)


def test_plan_usa_whatsapp_sin_checkout_de_pago():
    """Todos los planes usan WhatsApp: no hay checkout de pago en el modelo vigente."""
    html = str(_render_planes([_plan_base()]))
    assert "wa.me/541100000000" in html
    assert "app.datamaq.com.ar/suscripcion" not in html


def test_plan_sin_telefono_usa_contact():
    """Si no hay teléfono, la CTA cae a /contact."""
    html = str(_render_planes([_plan_base()], phone=None))
    assert 'href="/contact"' in html
