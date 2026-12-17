"""tests/unit/test_rangos_cloudflare.py — la lista de rangos de Cloudflare no queda vieja (datamaq#228).

La app confía en CF-Connecting-IP solo desde estos rangos. Si Cloudflare suma uno y la
lista no se actualiza, los usuarios de ese rango vuelven a compartir el rate limit.
"""

import sys
from datetime import date
from pathlib import Path
from typing import Any

import yaml

ARCHIVO = Path("data") / "config" / "cloudflare_ips.yaml"
MAX_DIAS = 180

sys.path.insert(0, "scripts")
from actualizar_rangos_cloudflare import diff_legible, renderizar  # type: ignore[import-not-found]  # noqa: E402


def _datos() -> dict[str, Any]:
    datos: dict[str, Any] = yaml.safe_load(ARCHIVO.read_text(encoding="utf-8"))
    return datos


def test_lista_con_fecha_de_actualizacion_reciente() -> None:
    actualizado = _datos().get("actualizado")
    assert actualizado, "cloudflare_ips.yaml tiene que traer `actualizado: AAAA-MM-DD`"
    dias = (date.today() - date.fromisoformat(str(actualizado))).days
    assert dias <= MAX_DIAS, (
        f"Los rangos de Cloudflare tienen {dias} días: correr python3 scripts/actualizar_rangos_cloudflare.py"
    )


def test_render_y_diff_del_script() -> None:
    actual = {"ipv4": ["1.1.1.0/24", "2.2.2.0/24"], "ipv6": ["2400:cb00::/32"]}
    nuevo = {"ipv4": ["1.1.1.0/24", "3.3.3.0/24"], "ipv6": ["2400:cb00::/32"]}
    assert diff_legible(actual, nuevo) == ["+ ipv4: 3.3.3.0/24", "- ipv4: 2.2.2.0/24"]  # type: ignore[reportUnknownArgumentType]
    texto = str(renderizar(nuevo, date(2026, 11, 28)))  # type: ignore[reportUnknownArgumentType]
    datos: dict[str, Any] = yaml.safe_load(texto)
    assert datos == {"actualizado": "2026-11-28", **nuevo}
