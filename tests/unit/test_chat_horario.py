"""tests/unit/test_chat_horario.py — Horario de atención y texto de cuándo se responde (P-11)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from src.domain.chat.value_objects.horario import leer_horario

ZONA = ZoneInfo("America/Argentina/Buenos_Aires")
HORARIO = leer_horario("lun-vie 08:00-18:00 America/Argentina/Buenos_Aires")


def _ba(dia: int, hora: int, minuto: int) -> datetime:
    """Diciembre de 2026: el 21 es lunes."""
    return datetime(2026, 12, dia, hora, minuto, tzinfo=ZONA)


def test_el_horario_se_lee() -> None:
    assert HORARIO is not None
    assert HORARIO.dias == frozenset(range(5))


@pytest.mark.parametrize(
    ("momento", "atiende"),
    [
        (_ba(21, 7, 59), False),
        (_ba(21, 8, 0), True),
        (_ba(21, 17, 59), True),
        (_ba(21, 18, 0), False),
        (_ba(26, 11, 0), False),  # sábado
    ],
)
def test_limites_del_horario(momento: datetime, atiende: bool) -> None:
    assert HORARIO is not None
    assert HORARIO.en_atencion(momento) is atiende


def test_viernes_a_la_noche_responden_el_lunes() -> None:
    assert HORARIO is not None
    assert "lunes" in HORARIO.cuando_responden(_ba(25, 18, 30))


def test_sabado_y_despues_de_las_18_responden_el_proximo_dia_habil() -> None:
    assert HORARIO is not None
    assert HORARIO.cuando_responden(_ba(26, 11, 0)) == "el próximo día hábil (el lunes) a partir de las 08:00"
    assert HORARIO.cuando_responden(_ba(22, 19, 0)) == "el próximo día hábil (mañana) a partir de las 08:00"


def test_antes_de_abrir_responden_hoy_y_en_horario_en_breve() -> None:
    assert HORARIO is not None
    assert HORARIO.cuando_responden(_ba(21, 7, 59)) == "hoy a partir de las 08:00"
    assert HORARIO.cuando_responden(_ba(21, 8, 0)) == "en breve"


def test_se_compara_en_la_zona_del_horario_aunque_el_reloj_este_en_utc() -> None:
    assert HORARIO is not None
    utc = datetime(2026, 12, 21, 10, 59, tzinfo=ZoneInfo("UTC"))  # 07:59 en Buenos Aires
    assert not HORARIO.en_atencion(utc)


@pytest.mark.parametrize("texto", ["", "siempre", "lun-vie 08:00-18:00 Marte/Fobos", "xxx-vie 08:00-18:00 UTC"])
def test_un_horario_ilegible_es_none(texto: str) -> None:
    assert leer_horario(texto) is None
