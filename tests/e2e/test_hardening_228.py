"""tests/e2e/test_hardening_228.py — endurecimiento de la app de www (datamaq#228, hallazgos de DevOps).

1. /dev/preview responde 404 fuera de desarrollo local (www-dev incluido).
2. /metrics solo con token o desde un scraper local sin headers de proxy.
3. /csp-report acota tamaño (413) y content-type (415).
4. La IP del rate limit sale de CF-Connecting-IP/X-Forwarded-For solo si el peer es un
   proxy de confianza: rotar esos headers desde otra IP no esquiva el límite.
"""

from collections.abc import AsyncIterator, Iterator
from typing import Any

import pytest
from fastapi import Request
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app
from src.infrastructure.fastapi.middleware import _rate_store, get_client_ip  # type: ignore[reportPrivateUsage]
from src.infrastructure.settings.config import config

_EXTERNO = ("203.0.113.9", 5555)


@pytest.fixture(autouse=True)
def _limpiar_rate_limit() -> Iterator[None]:
    _rate_store.clear()
    yield
    _rate_store.clear()


# --- 1. /dev/preview ----------------------------------------------------------


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize(  # type: ignore
    ("debug", "entorno", "staging", "esperado"),
    [
        (False, "production", False, 404),
        (True, "production", False, 404),
        (True, "staging", True, 404),
        (True, "development", False, 200),
    ],
)
async def test_dev_preview_solo_en_desarrollo(
    monkeypatch: pytest.MonkeyPatch, debug: bool, entorno: str, staging: bool, esperado: int
) -> None:
    monkeypatch.setattr(config, "DEBUG", debug)
    monkeypatch.setattr(config, "ENVIRONMENT", entorno)
    monkeypatch.setattr(config, "IS_STAGING", staging)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://datamaq.com.ar") as ac:
        resp = await ac.get("/dev/preview/index")
    assert resp.status_code == esperado
    if esperado == 404:
        assert "GIT_COMMIT_SHA" not in resp.text


# --- 2. /metrics --------------------------------------------------------------


@pytest.mark.asyncio  # type: ignore
async def test_metrics_scraper_local_sin_proxy_ok() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://127.0.0.1:8005") as ac:
        resp = await ac.get("/metrics")
    assert resp.status_code == 200
    assert "http_requests_total" in resp.text or resp.text == "" or "# " in resp.text


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("header", ["X-Forwarded-For", "X-Real-IP", "CF-Connecting-IP"])  # type: ignore
async def test_metrics_a_traves_del_proxy_da_404(header: str) -> None:
    """Desde Internet, Nginx conecta por loopback pero agrega headers de proxy."""
    async with AsyncClient(transport=ASGITransport(app=app), base_url="https://www-dev.datamaq.com.ar") as ac:
        resp = await ac.get("/metrics", headers={header: "198.51.100.7"})
    assert resp.status_code == 404


@pytest.mark.asyncio  # type: ignore
async def test_metrics_desde_otra_ip_da_404() -> None:
    async with AsyncClient(transport=ASGITransport(app=app, client=_EXTERNO), base_url="http://test") as ac:
        resp = await ac.get("/metrics")
    assert resp.status_code == 404


@pytest.mark.asyncio  # type: ignore
async def test_metrics_con_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "METRICS_TOKEN", "token-de-prueba")
    async with AsyncClient(transport=ASGITransport(app=app, client=_EXTERNO), base_url="http://test") as ac:
        ok = await ac.get("/metrics", headers={"Authorization": "Bearer token-de-prueba"})
        mal = await ac.get("/metrics", headers={"Authorization": "Bearer otro"})
    assert ok.status_code == 200
    assert mal.status_code == 404


# --- 3. /csp-report -----------------------------------------------------------


@pytest.mark.asyncio  # type: ignore
@pytest.mark.parametrize("tipo", ["application/csp-report", "application/json", "application/reports+json"])  # type: ignore
async def test_csp_report_acepta_tipos_validos(tipo: str) -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        resp = await ac.post("/csp-report", content=b'{"csp-report": {}}', headers={"Content-Type": tipo})
    assert resp.status_code == 204


@pytest.mark.asyncio  # type: ignore
async def test_csp_report_rechaza_otro_content_type() -> None:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        resp = await ac.post("/csp-report", content=b"hola", headers={"Content-Type": "text/plain"})
    assert resp.status_code == 415


@pytest.mark.asyncio  # type: ignore
async def test_csp_report_rechaza_cuerpo_grande() -> None:
    grande = b'{"x": "' + b"a" * (config.CSP_REPORT_MAX_BYTES + 10) + b'"}'
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        resp = await ac.post("/csp-report", content=grande, headers={"Content-Type": "application/csp-report"})
    assert resp.status_code == 413


@pytest.mark.asyncio  # type: ignore
async def test_csp_report_corta_el_stream_sin_content_length() -> None:
    """Un cuerpo chunked sin Content-Length también se corta al pasar el límite."""

    async def _chunks() -> AsyncIterator[bytes]:
        for _ in range(4):
            yield b"a" * (config.CSP_REPORT_MAX_BYTES // 2)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        resp = await ac.post("/csp-report", content=_chunks(), headers={"Content-Type": "application/json"})
    assert resp.status_code == 413


# --- 4. IP del cliente --------------------------------------------------------


def _request(peer: str, headers: list[tuple[bytes, bytes]]) -> Request:
    return Request({"type": "http", "method": "POST", "path": "/", "headers": headers, "client": (peer, 1)})


def test_headers_de_proxy_ignorados_si_el_peer_no_es_de_confianza() -> None:
    falsos = [(b"cf-connecting-ip", b"198.51.100.1"), (b"x-forwarded-for", b"198.51.100.2")]
    assert get_client_ip(_request("203.0.113.9", falsos)) == "203.0.113.9"
    assert get_client_ip(_request("127.0.0.1", falsos)) == "198.51.100.1"


def test_proxies_de_confianza_configurables(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(config, "TRUSTED_PROXIES", frozenset({"10.0.0.5"}))
    headers = [(b"cf-connecting-ip", b"198.51.100.1")]
    assert get_client_ip(_request("10.0.0.5", headers)) == "198.51.100.1"
    assert get_client_ip(_request("127.0.0.1", headers)) == "127.0.0.1"


@pytest.mark.asyncio  # type: ignore
async def test_rotar_headers_desde_ip_directa_no_esquiva_el_rate_limit() -> None:
    """Falsificación: una conexión directa al origen rota CF-Connecting-IP en cada envío."""
    codigos: list[int] = []
    async with AsyncClient(transport=ASGITransport(app=app, client=_EXTERNO), base_url="http://test") as ac:
        for i in range(config.RATE_LIMIT_MAX_REQUESTS + 1):
            resp = await ac.post(
                "/api/v1/contact",
                json={},
                headers={"CF-Connecting-IP": f"198.51.100.{i + 1}", "X-Forwarded-For": f"192.0.2.{i + 1}"},
            )
            codigos.append(resp.status_code)
    assert codigos[-1] == 429, codigos
    assert 429 not in codigos[:-1], codigos


# --- 4b. Escenario real: uvicorn con proxy-headers detrás de Nginx y Cloudflare --------
# uvicorn 0.49 con --proxy-headers (127.0.0.1 de confianza) reescribe request.client con
# el primer host no confiable del X-Forwarded-For, de derecha a izquierda: en el tráfico
# legítimo ("cliente, nodo-CF") la app ve el NODO DE CLOUDFLARE como cliente.

_NODO_CF = "172.70.1.1"  # dentro de 172.64.0.0/13 (Cloudflare)


def _app_detras_de_nginx() -> Any:
    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware

    return ProxyHeadersMiddleware(app, trusted_hosts="127.0.0.1")


async def _enviar(ac: AsyncClient, headers: dict[str, str]) -> int:
    resp = await ac.post("/api/v1/contact", json={}, headers=headers)
    return resp.status_code


@pytest.mark.asyncio  # type: ignore
async def test_clientes_distintos_por_el_mismo_nodo_cf_no_comparten_balde() -> None:
    """Sin los rangos de CF, el cuarto cliente del mismo PoP recibiría 429 (datamaq#228)."""
    transport = ASGITransport(app=_app_detras_de_nginx(), client=("127.0.0.1", 1))
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        codigos = [
            await _enviar(ac, {"X-Forwarded-For": f"198.51.100.{i}, {_NODO_CF}", "CF-Connecting-IP": f"198.51.100.{i}"})
            for i in range(1, config.RATE_LIMIT_MAX_REQUESTS + 3)
        ]
    assert 429 not in codigos, codigos


@pytest.mark.asyncio  # type: ignore
async def test_mismo_cliente_por_cf_si_se_limita() -> None:
    transport = ASGITransport(app=_app_detras_de_nginx(), client=("127.0.0.1", 1))
    headers = {"X-Forwarded-For": f"198.51.100.20, {_NODO_CF}", "CF-Connecting-IP": "198.51.100.20"}
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        codigos = [await _enviar(ac, headers) for _ in range(config.RATE_LIMIT_MAX_REQUESTS + 1)]
    assert codigos[-1] == 429 and 429 not in codigos[:-1], codigos


@pytest.mark.asyncio  # type: ignore
async def test_conexion_directa_al_origen_rotando_headers_no_esquiva_el_limite() -> None:
    """Un atacante que entra directo: Nginx agrega su IP real al final del XFF."""
    transport = ASGITransport(app=_app_detras_de_nginx(), client=("127.0.0.1", 1))
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        codigos = [
            await _enviar(
                ac,
                {"X-Forwarded-For": f"198.51.100.{i}, {_NODO_CF}, 203.0.113.9", "CF-Connecting-IP": f"198.51.100.{i}"},
            )
            for i in range(1, config.RATE_LIMIT_MAX_REQUESTS + 2)
        ]
    assert codigos[-1] == 429, codigos


def test_rangos_cloudflare() -> None:
    from src.infrastructure.fastapi.utils.red import es_nodo_cloudflare, rangos_cloudflare

    assert len(rangos_cloudflare()) >= 20
    assert es_nodo_cloudflare(_NODO_CF)
    assert es_nodo_cloudflare("2606:4700::1")
    assert not es_nodo_cloudflare("203.0.113.9")
    assert not es_nodo_cloudflare("127.0.0.1")
    assert not es_nodo_cloudflare("no-es-ip")
