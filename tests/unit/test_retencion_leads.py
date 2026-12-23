"""tests/unit/test_retencion_leads.py — Plazos de conservación de consultas: 24 meses y 10 años (2026-12-20)."""

from datetime import datetime, timedelta

from src.domain.leads.services.retencion import PlazosConservacion, RegistroRetencion, sumar_meses, vencio

AHORA = datetime(2026, 12, 20, 12, 0)
PLAZOS = PlazosConservacion()


def test_sumar_meses_usa_meses_calendario() -> None:
    assert sumar_meses(datetime(2024, 12, 20, 12), 24) == datetime(2026, 12, 20, 12)
    assert sumar_meses(datetime(2026, 12, 20, 12), -24) == datetime(2024, 12, 20, 12)


def test_sumar_meses_ajusta_el_dia_que_no_existe() -> None:
    assert sumar_meses(datetime(2026, 1, 31), 1) == datetime(2026, 2, 28)
    assert sumar_meses(datetime(2024, 2, 29), 12) == datetime(2025, 2, 28)


def test_no_convertida_vence_pasados_24_meses_del_ultimo_contacto() -> None:
    limite = sumar_meses(AHORA, -24)
    assert vencio(RegistroRetencion("a", limite + timedelta(days=1)), AHORA, PLAZOS) is False
    assert vencio(RegistroRetencion("b", limite), AHORA, PLAZOS) is False  # justo en el plazo, todavía se conserva
    assert vencio(RegistroRetencion("c", limite - timedelta(days=1)), AHORA, PLAZOS) is True


def test_el_ultimo_contacto_es_la_fecha_mas_reciente() -> None:
    viejo = sumar_meses(AHORA, -30)
    reciente = AHORA - timedelta(days=10)
    registro = RegistroRetencion("a", viejo, contacted_at=reciente)
    assert registro.ultimo_contacto == reciente
    assert vencio(registro, AHORA, PLAZOS) is False  # lo contactamos hace 10 días: el plazo corre desde ahí


def test_convertida_se_conserva_10_anios() -> None:
    hace_3_anios = sumar_meses(AHORA, -36)
    assert vencio(RegistroRetencion("a", hace_3_anios, converted_at=hace_3_anios), AHORA, PLAZOS) is False
    limite = sumar_meses(AHORA, -120)
    alta = limite - timedelta(days=30)
    assert vencio(RegistroRetencion("b", alta, converted_at=limite + timedelta(days=1)), AHORA, PLAZOS) is False
    assert vencio(RegistroRetencion("c", alta, converted_at=limite - timedelta(days=1)), AHORA, PLAZOS) is True
