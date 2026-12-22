"""tests/unit/test_deploy_and_frontend_rules.py — Pruebas unitarias para tests/deploy y tests/frontend."""

from __future__ import annotations

from pathlib import Path

from tests.deploy.test_deploy import verify_deploy_sin_config_real_ni_secretos
from tests.frontend.test_css import verify_css_reglas
from tests.frontend.test_js_html import verify_js_html_reglas


def _write(base: Path, rel: str, content: str) -> None:
    target = base / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def test_deploy_detecta_config_real_y_secretos(tmp_path: Path) -> None:
    """deploy/ solo permite *.ejemplo para configs y nunca credenciales reales."""
    _write(tmp_path, "deploy/app.service.ejemplo", "Environment=TOKEN=__API_TOKEN__\n")
    _write(tmp_path, "deploy/app.service", "[Service]\nExecStart=/bin/true\n")
    _write(tmp_path, "deploy/vhost.conf.ejemplo", "password=miClaveRealSuperSecreta\n")

    errors = verify_deploy_sin_config_real_ni_secretos(tmp_path)
    assert any("app.service" in e and "DEPLOY CONFIG" in e for e in errors)
    assert any("vhost.conf.ejemplo" in e and "DEPLOY SECRETO" in e for e in errors)
    assert not any("app.service.ejemplo" in e for e in errors)


def test_css_reglas_detecta_color_breakpoint_e_inline(tmp_path: Path) -> None:
    """CSS plano solo define colores/tema en tokens.css y respeta breakpoints declarados."""
    _write(
        tmp_path,
        "static/css/tokens.css",
        "/* breakpoints: 768px 640px */\n:root { --bg: #ffffff; }\n",
    )
    _write(
        tmp_path,
        "static/css/inicio.css",
        ".card { color: #000000; }\n@media (max-width: 900px) { .card { display: block; } }\n",
    )
    _write(tmp_path, "public/index.html", '<div style="color:red">hola</div>\n')

    errors = verify_css_reglas(tmp_path)
    assert any("CSS COLOR" in e and "inicio.css" in e for e in errors)
    assert any("CSS BREAKPOINT" in e and "900px" in e for e in errors)
    assert any("CSS INLINE" in e and "index.html" in e for e in errors)


def test_js_html_reglas_detecta_inline_eventos_y_modulo_invalido(tmp_path: Path) -> None:
    """HTML/Jinja2 prohíbe on*=, scripts inline ejecutables y modules que no apunten a arranque.js."""
    _write(tmp_path, "static/js/cotizacion/arranque.js", "export default {};\n")
    _write(
        tmp_path,
        "public/index.html",
        '<button onclick="go()">x</button>'
        "<script>alert(1)</script>"
        '<script type="application/json" id="config">{bad json}</script>'
        '<script type="module" src="/assets/js/cotizacion/vista.js"></script>',
    )

    errors = verify_js_html_reglas(tmp_path)
    assert any("HTML EVENTO" in e for e in errors)
    assert any("HTML SCRIPT INLINE" in e for e in errors)
    assert any("HTML CONFIG JSON" in e for e in errors)
    assert any("JS MODULE" in e and "arranque.js" in e for e in errors)
