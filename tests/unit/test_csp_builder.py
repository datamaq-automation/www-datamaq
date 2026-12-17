"""tests/unit/test_csp_builder.py — Tests unitarios del builder declarativo de Content-Security-Policy."""

from src.infrastructure.fastapi.csp import build_csp


def test_build_csp_incluye_directivas_requeridas() -> None:
    csp = build_csp()
    for directive in (
        "default-src",
        "script-src",
        "style-src",
        "img-src",
        "connect-src",
        "font-src",
        "frame-src",
        "report-uri",
    ):
        assert f"{directive} " in csp


def test_build_csp_incluye_cloudflare() -> None:
    csp = build_csp()
    assert "https://static.cloudflareinsights.com" in csp
    assert "https://cloudflareinsights.com" in csp


def test_build_csp_report_uri_conectado() -> None:
    csp = build_csp()
    assert "report-uri /csp-report" in csp


def test_build_csp_inyecta_telemetria() -> None:
    csp = build_csp(("https://api.datamaq.com.ar", "wss://api.datamaq.com.ar/ws/live"), environment="development")
    assert "https://api.datamaq.com.ar" in csp
    assert "wss://api.datamaq.com.ar/ws/live" in csp
    # La telemetría debe quedar dentro de connect-src
    assert "connect-src 'self' ws: wss:" in csp


def test_build_csp_produccion_purga_origenes_locales_y_comodines() -> None:
    csp = build_csp(environment="production")
    # Purgar estrictamente orígenes de desarrollo
    for forbidden in (
        "http://localhost:*",
        "http://127.0.0.1:*",
        "ws://localhost:*",
        "ws://127.0.0.1:*",
    ):
        assert forbidden not in csp

    # Comodines abiertos no permitidos en connect-src en producción
    parts = dict(directive.split(" ", 1) for directive in csp.split("; "))
    connect_src_tokens = parts["connect-src"].split(" ")
    assert "ws:" not in connect_src_tokens
    assert "wss:" not in connect_src_tokens

    # WebSocket exclusivo de infraestructura garantizado
    assert "wss://api.datamaq.com.ar" in connect_src_tokens
    assert "'self'" in connect_src_tokens
    assert "https://www.google-analytics.com" in connect_src_tokens
    assert "https://challenges.cloudflare.com" in connect_src_tokens


def test_build_csp_staging_purga_origenes_locales() -> None:
    csp = build_csp(environment="staging")
    assert "http://localhost:*" not in csp
    assert "ws://localhost:*" not in csp
    parts = dict(directive.split(" ", 1) for directive in csp.split("; "))
    connect_src_tokens = parts["connect-src"].split(" ")
    assert "ws:" not in connect_src_tokens
    assert "wss:" not in connect_src_tokens
    assert "wss://api.datamaq.com.ar" in connect_src_tokens


def test_build_csp_desarrollo_conserva_origenes_locales() -> None:
    csp = build_csp(environment="development")
    assert "http://localhost:*" in csp
    assert "http://127.0.0.1:*" in csp
    assert "ws://localhost:*" in csp
    assert "ws://127.0.0.1:*" in csp
    parts = dict(directive.split(" ", 1) for directive in csp.split("; "))
    connect_src_tokens = parts["connect-src"].split(" ")
    assert "ws:" in connect_src_tokens
    assert "wss:" in connect_src_tokens


def test_build_csp_produccion_ignora_telemetria_localhost() -> None:
    csp = build_csp(
        ("http://localhost:8000", "ws://localhost:8000/ws/live", "https://api.datamaq.com.ar"),
        environment="production",
    )
    assert "http://localhost:8000" not in csp
    assert "ws://localhost:8000/ws/live" not in csp
    assert "https://api.datamaq.com.ar" in csp


def test_build_csp_determinista() -> None:
    assert build_csp(("https://a.example",)) == build_csp(("https://a.example",))


def test_build_csp_conserva_dominios_ads_clarity() -> None:
    csp = build_csp()
    assert "https://www.googleadservices.com" in csp
    assert "https://googleads.g.doubleclick.net" in csp
    assert "https://stats.g.doubleclick.net" in csp
    assert "https://scripts.clarity.ms" in csp
    assert "https://c.bing.com" in csp


def test_build_csp_sin_telemetria_sin_espacios() -> None:
    csp = build_csp()
    assert "  " not in csp
    assert not csp.endswith(" ")
