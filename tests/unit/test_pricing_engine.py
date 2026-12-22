"""tests/unit/test_pricing_engine.py — Pruebas unitarias para el motor de pricing WBS, calculadora y switch booleano."""

from pathlib import Path

import pytest

from src.application.content.use_cases.pricing_service import PricingService

SAMPLE_PRICING_YAML = """
config:
  currency: "ARS"
  show_public_prices: false
  resumen_whatsapp:
    condiciones:
      - "Financiación en cuotas productivas disponible con Pactar Digital."

viaticos_zonas:
  garin_escobar:
    nombre: "Garín / Escobar"
    cp_list: ["1619", "1625", "1623"]
    tarifa_ars: 50000
  pilar_parque_industrial:
    nombre: "Pilar / Parque Industrial"
    cp_list: ["1629", "1630", "1631"]
    tarifa_ars: 50000
  campana_zarate:
    nombre: "Campana / Zárate"
    cp_list: ["2804", "2800"]
    tarifa_ars: 60000
  base_general_gba_norte_ars: 50000

wbs_subitems:
  b_instalacion_estandar:
    codigo: "b"
    nombre: "Instalación estándar de analizador en riel DIN + 3 TIs"
    tarifa_ars: 260000
  c_adicional_termica:
    codigo: "c"
    nombre: "Adicional provisión e instalación de térmica dedicada"
    tarifa_ars: 80000
  d_adicional_acondicionamiento_tablero:
    codigo: "d"
    nombre: "Adicional por acondicionamiento de tablero desprolijo"
    tarifa_ars: 120000
  e_configuracion_cloud:
    codigo: "e"
    nombre: "Configuración, calibración y enlace cloud de telemetría"
    tarifa_ars: 140000

relevamiento_inicial:
  diagnostico_base_ars: 55000
  deducible_100_pct_obra: true

consultoria_escalonada:
  t2_pequena_demanda:
    categoria: "T2"
    rango: "10 kW a 50 kW"
    tarifa_base_ars: 350000
    descripcion: "Diagnóstico de potencia contratada."
  t3_baja_tension:
    categoria: "T3 BT"
    rango: "> 50 kW (Baja Tensión)"
    tarifa_base_ars: 650000
    descripcion: "Auditoría de demanda cuartohoraria."
  t3_media_tension:
    categoria: "T3 MT"
    rango: "Cámara o Transformador Propio (13.2 kV)"
    tarifa_base_ars: 850000
    descripcion: "Auditoría integral de transformador."
  bonificacion_acometidas_adicionales_pct: 0.50

servicios_remotos:
  tele_peritaje_documental:
    nombre: "Tele-Peritaje Forense de Facturación (12 meses)"
    tarifa_ars: 150000
  capacitacion_in_company_virtual:
    nombre: "Capacitación Corporativa In-Company Virtual"
    tarifa_ars: 450000
"""


@pytest.fixture
def pricing_service(tmp_path: Path) -> PricingService:
    content_dir = tmp_path / "content"
    content_dir.mkdir(parents=True, exist_ok=True)
    (content_dir / "pricing_structure.yaml").write_text(SAMPLE_PRICING_YAML, encoding="utf-8")
    return PricingService(data_dir=str(tmp_path))


def test_pricing_service_loads_config(pricing_service: PricingService):
    config = pricing_service.get_config()
    assert "wbs_subitems" in config
    assert "viaticos_zonas" in config
    assert "descuento_suscriptor" not in config.get("config", {})
    assert "suscripcion-datamaq" not in config.get("planes_referencia_publica", {})
    assert pricing_service.is_public_pricing_enabled() is False


def test_resolver_viaticos_by_postal_code(pricing_service: PricingService):
    # Garín
    tarifa, zona = pricing_service.resolver_viaticos("1619")
    assert tarifa == 50000
    assert "Garín" in zona

    # Pilar
    tarifa, zona = pricing_service.resolver_viaticos("1629")
    assert tarifa == 50000
    assert "Pilar" in zona

    # Campana
    tarifa, zona = pricing_service.resolver_viaticos("2804")
    assert tarifa == 60000
    assert "Campana" in zona

    # CP desconocido (fallback base GBA Norte)
    tarifa, zona = pricing_service.resolver_viaticos("9999")
    assert tarifa == 50000
    assert "9999" in zona


def test_calcular_presupuesto_obra_punto_estandar(pricing_service: PricingService):
    # Punto estándar 2026 (b: $260.000 + e: $140.000 + viáticos Garín: $50.000 = $450.000)
    presupuesto = pricing_service.calcular_presupuesto_obra(
        codigos_subitems=["b", "e"],
        cp="1619",
    )

    assert presupuesto.subtotal_mano_obra_ars == 400000
    assert presupuesto.viaticos_ars == 50000
    assert presupuesto.subtotal_bruto_ars == 450000
    assert presupuesto.descuentos_aplicados == []
    assert presupuesto.total_descuentos_ars == 0
    assert presupuesto.total_neto_ars == 450000
    assert len(presupuesto.subitems) == 2


def test_calcular_presupuesto_obra_integral_con_acondicionamiento_y_termica(pricing_service: PricingService):
    # Obra compleja 2026: Instalación (b: 260k) + Térmica (c: 80k) + Acondicionamiento (d: 120k) + Cloud (e: 140k) + Viáticos (50k) = $650.000
    presupuesto = pricing_service.calcular_presupuesto_obra(
        codigos_subitems=["b", "c", "d", "e"],
        cp="1629",
    )

    assert presupuesto.subtotal_mano_obra_ars == 600000
    assert presupuesto.viaticos_ars == 50000
    assert presupuesto.subtotal_bruto_ars == 650000
    assert presupuesto.total_neto_ars == 650000
    assert len(presupuesto.subitems) == 4


def test_diagnostico_inicial_deducible(pricing_service: PricingService):
    # $450.000 con $55.000 deducibles de la visita de peritaje preliminar = $395.000
    p_diag = pricing_service.calcular_presupuesto_obra(
        codigos_subitems=["b", "e"],
        cp="1619",
        aplico_diagnostico_previo=True,
    )
    assert p_diag.diagnostico_previo_bonificado_ars == 55000
    assert p_diag.total_neto_ars == 395000
    assert p_diag.ahorro_total_ars == 55000


def test_resumen_whatsapp_formato(pricing_service: PricingService):
    presupuesto = pricing_service.calcular_presupuesto_obra(
        codigos_subitems=["b", "e"],
        cp="1619",
        aplico_diagnostico_previo=True,
    )

    wa_text = presupuesto.resumen_whatsapp
    assert "DATAMAQ" in wa_text
    assert "Garín" in wa_text
    assert "TOTAL NETO ESTIMADO" in wa_text
    assert "Peritaje Inicial Deducible" in wa_text
    assert "Pactar Digital" in wa_text  # condiciones leídas desde YAML, no hardcodeadas
    assert "$0" not in wa_text


def test_switch_show_public_prices(pricing_service: PricingService):
    # Cuando show_public_prices es False (por defecto): siempre el default del propio plan
    assert pricing_service.get_plan_display_price("plataforma-free", default_price="$0") == "$0"
    assert pricing_service.get_plan_display_price("instalacion-hardware") == "A cotizar"
    assert pricing_service.get_plan_display_price("consultoria-energia") == "A cotizar"
    assert pricing_service.get_plan_display_price("predios-submetering") == "A cotizar"


def test_precio_publico_sin_definir_cae_al_default(tmp_path: Path):
    """`precio_base_ars: null` con precios públicos activos devuelve el texto del plan, no un monto."""
    yaml_text = (
        "config:\n"
        "  show_public_prices: true\n"
        "planes_referencia_publica:\n"
        "  con-precio: {precio_base_ars: 450000}\n"
        "  sin-precio: {precio_base_ars: null}\n"
    )
    (tmp_path / "content").mkdir()
    (tmp_path / "content" / "pricing_structure.yaml").write_text(yaml_text, encoding="utf-8")
    svc = PricingService(data_dir=str(tmp_path))
    assert svc.get_plan_display_price("con-precio") == "$450.000"
    assert svc.get_plan_display_price("sin-precio", default_price="a consultar") == "a consultar"


def test_obtener_tarifas_consultoria_escalonada(pricing_service: PricingService):
    tarifas = pricing_service.obtener_tarifas_consultoria()
    assert len(tarifas) >= 3
    cats = {t.categoria: t.tarifa_base_ars for t in tarifas}
    assert cats["T2"] == 350000
    assert cats["T3 BT"] == 650000
    assert cats["T3 MT"] == 850000


def test_obtener_lineas_remotas(pricing_service: PricingService):
    remotos = pricing_service.obtener_lineas_remotas()
    assert remotos.tele_peritaje_ars == 150000
    assert remotos.capacitacion_in_company_ars == 450000
    # C-01: Cero facturación de software / MRR SaaS bonificado
    assert remotos.datamaq_insights_min_ars == 0.0
    assert remotos.datamaq_insights_max_ars == 0.0


def test_calcular_payback_t2_metalurgica(pricing_service: PricingService):
    # Caso 1: PyME Metalúrgica Tigre (T2)
    # Pérdida mensual: $395.400 / Inversión: $1.195.000 -> Payback ~91 días (~3 meses)
    payback = pricing_service.calcular_payback(
        categoria_tarifa="T2",
        perdida_mensual_ars=395400,
        inversion_total_ars=1195000,
    )
    assert payback.dias_payback in (90, 91)
    assert payback.meses_payback == 3.0
    assert payback.ahorro_anual_proyectado_ars == (395400 * 12) - 1195000
    assert "T2" in payback.resumen_ejecutivo_cfo
    assert "Pactar Digital" in payback.resumen_ejecutivo_cfo


def test_calcular_payback_t3_inyectora_plastico(pricing_service: PricingService):
    # Caso 2: Inyectora de Plásticos Pilar (T3 BT)
    # Pérdida mensual: $3.931.900 / Inversión: $4.245.000 -> Payback 32 días (~1.1 meses)
    payback = pricing_service.calcular_payback(
        categoria_tarifa="T3 BT",
        perdida_mensual_ars=3931900,
        inversion_total_ars=4245000,
    )
    assert payback.dias_payback == 32
    assert payback.meses_payback == 1.1
    assert payback.ahorro_anual_proyectado_ars == (3931900 * 12) - 4245000
    assert "T3 BT" in payback.resumen_ejecutivo_cfo


def test_calcular_payback_validaciones(pricing_service: PricingService):
    with pytest.raises(ValueError, match="mayor a 0"):
        pricing_service.calcular_payback("T2", 0, 100000)
    with pytest.raises(ValueError, match="mayor a 0"):
        pricing_service.calcular_payback("T2", 100000, -500)


def test_pricing_service_fallback_sin_yaml(tmp_path: Path):
    """Sin pricing_structure.yaml en disco, el servicio opera con fallback seguro sin precios públicos."""
    svc = PricingService(data_dir=str(tmp_path))
    config = svc.get_config()
    assert config["config"]["show_public_prices"] is False
    assert svc.is_public_pricing_enabled() is False
    assert svc.get_plan_display_price("instalacion-hardware") == "A cotizar"
