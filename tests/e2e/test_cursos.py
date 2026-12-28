"""tests/e2e/test_cursos.py"""

import pytest
from httpx import ASGITransport, AsyncClient

from src.infrastructure.fastapi.app import app


@pytest.mark.asyncio
async def test_cursos_catalog_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Cursos y formación para tu equipo" in response.text
    assert "Entendé tu factura de energía" in response.text


@pytest.mark.asyncio
async def test_curso_detail_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos/lenguajes-electronicos-basico")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Lenguajes Electrónicos: Nivel Básico" in response.text
    assert "Sección A: Fundamentos de la Programación" in response.text
    assert "Cap 1: Introducción a la Programación" in response.text
    assert 'content="noindex, nofollow"' in response.text or "noindex, nofollow" in response.text


@pytest.mark.asyncio
async def test_lesson_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos/lenguajes-electronicos-basico/pasos-desarrollar-programa")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "1.1 ¿Qué es programar? Pasos para desarrollar un programa" in response.text


@pytest.mark.asyncio
async def test_invalid_course_returns_410():
    """Un curso sin equivalente vigente responde 410, no un 301 masivo a /cursos (soft-404)."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos/curso-inexistente", follow_redirects=False)

    assert response.status_code == 410


@pytest.mark.asyncio
async def test_invalid_lesson_redirects_to_its_course():
    """Una lección vieja de un curso vigente va a ese curso."""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos/lenguajes-electronicos-basico/leccion-inexistente", follow_redirects=False)

    assert response.status_code == 301
    assert response.headers["location"] == "/cursos/lenguajes-electronicos-basico"


@pytest.mark.asyncio
async def test_sitemap_includes_courses():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/sitemap.xml")

    assert response.status_code == 200
    assert "https://datamaq.com.ar/cursos" in response.text
    assert "https://datamaq.com.ar/cursos/entende-tu-factura-energia" in response.text
    assert "https://datamaq.com.ar/cursos/ia-mcp-skills-productividad" in response.text
    assert "https://datamaq.com.ar/cursos/opencode-profundizacion" in response.text
    # Cursos académicos para alumnos no se indexan en sitemap
    assert "https://datamaq.com.ar/cursos/lenguajes-electronicos-basico" not in response.text


@pytest.mark.asyncio
async def test_default_instructor_redirects():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos/instructor", follow_redirects=False)

    assert response.status_code == 307
    assert response.headers["location"] == "/cursos/instructor/agustin-bustos"


@pytest.mark.asyncio
async def test_instructor_detail_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos/instructor/agustin-bustos")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]
    assert "Agustin Bustos" in response.text
    assert "Mantenimiento Industrial" in response.text
    assert "Entendé tu factura de energía" in response.text


@pytest.mark.asyncio
async def test_invalid_instructor_returns_404():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos/instructor/inexistente")

    assert response.status_code == 404
    assert "Página no encontrada" in response.text


@pytest.mark.asyncio
async def test_factura_course_catalog_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos")

    assert response.status_code == 200
    assert "Entendé tu factura de energía" in response.text


@pytest.mark.asyncio
async def test_curso_detail_includes_image_dimensions():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos/lenguajes-electronicos-basico")
    assert response.status_code == 200
    assert 'width="1200"' in response.text
    assert 'height="630"' in response.text


@pytest.mark.asyncio
async def test_cursos_pages_do_not_render_footer():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        for url in [
            "/cursos",
            "/cursos/lenguajes-electronicos-basico",
            "/cursos/lenguajes-electronicos-basico/pasos-desarrollar-programa",
            "/cursos/instructor/agustin-bustos",
        ]:
            response = await ac.get(url)
            assert response.status_code == 200
            assert 'class="c-home-footer"' not in response.text


@pytest.mark.asyncio
async def test_lenguajes_basico_academic_access():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # No aparece en el catálogo público sin parámetro view=all
        catalog_res = await ac.get("/cursos")
        assert "Lenguajes Electrónicos: Nivel Básico" not in catalog_res.text

        # Aparece con parámetro view=all
        all_catalog_res = await ac.get("/cursos?view=all")
        assert "Lenguajes Electrónicos: Nivel Básico" in all_catalog_res.text

        # Es accesible mediante URL directa con noindex
        detail_res = await ac.get("/cursos/lenguajes-electronicos-basico")
        assert detail_res.status_code == 200
        assert "Lenguajes Electrónicos: Nivel Básico" in detail_res.text
        assert "noindex, nofollow" in detail_res.text


@pytest.mark.asyncio
async def test_lenguajes_basico_detail_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos/lenguajes-electronicos-basico")

    assert response.status_code == 200
    assert "Lenguajes Electrónicos: Nivel Básico" in response.text
    assert "Sección A: Fundamentos de la Programación" in response.text
    assert "Algoritmos y Pseudo Código" in response.text


@pytest.mark.asyncio
async def test_lenguajes_basico_lesson_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos/lenguajes-electronicos-basico/algoritmos-pseudocodigo")

    assert response.status_code == 200
    assert "Algoritmos y Pseudo Código" in response.text
    assert "noindex, nofollow" in response.text


@pytest.mark.asyncio
async def test_lenguajes_intermedio_detail_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos/lenguajes-electronicos-intermedio")

    assert response.status_code == 200
    assert "Lenguajes Electrónicos: Nivel Intermedio" in response.text
    assert "C++17 Modular, Interfaces y GoogleTest" in response.text
    assert "Protocolos Binarios, JSON sin Heap y Transición a ESP32" in response.text


@pytest.mark.asyncio
async def test_lenguajes_intermedio_lesson_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos/lenguajes-electronicos-intermedio/struct-composicion-electrica")

    assert response.status_code == 200
    assert "Estructuras y composición eléctrica" in response.text
    assert "MetricasFase" in response.text


@pytest.mark.asyncio
async def test_lenguajes_avanzado_detail_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos/lenguajes-electronicos-avanzado")

    assert response.status_code == 200
    assert "Lenguajes Electrónicos: Nivel Avanzado" in response.text
    assert "Tiempo Real, Máquinas de Estado y Bus SPI" in response.text
    assert "FreeRTOS, Watchdog y Telemetría MQTT sobre TLS" in response.text


@pytest.mark.asyncio
async def test_lenguajes_avanzado_lesson_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos/lenguajes-electronicos-avanzado/millis-wraparound-heartbeat")

    assert response.status_code == 200
    assert "Temporización no bloqueante con millis(), wrap-around y heartbeat_vencido()" in response.text
    assert "millis()" in response.text


@pytest.mark.asyncio
async def test_lenguajes_ddd_lesson_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos/lenguajes-electronicos-avanzado/sntp-dns-tls-wificlientsecure")

    assert response.status_code == 200
    assert "Sincronización SNTP, DNS no bloqueante y TLS con WiFiClientSecure" in response.text
    assert "WiFiClientSecure" in response.text


@pytest.mark.asyncio
async def test_sitemap_excludes_academic_lenguajes_courses():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/sitemap.xml")

    assert response.status_code == 200
    assert "https://datamaq.com.ar/cursos/lenguajes-electronicos-basico" not in response.text
    assert "https://datamaq.com.ar/cursos/lenguajes-electronicos-intermedio" not in response.text
    assert "https://datamaq.com.ar/cursos/lenguajes-electronicos-avanzado" not in response.text


@pytest.mark.asyncio
async def test_laboratorio_so_academic_access():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # No aparece en el catálogo público
        catalog_res = await ac.get("/cursos")
        assert "Laboratorio de Sistemas Operativos: Nivel Inicial" not in catalog_res.text

        # Aparece en el catálogo con view=all
        all_catalog_res = await ac.get("/cursos?view=all")
        assert "Laboratorio de Sistemas Operativos: Nivel Inicial" in all_catalog_res.text

        # Es accesible mediante URL directa con noindex
        detail_res = await ac.get("/cursos/laboratorio-sistemas-operativos-inicial")
        assert detail_res.status_code == 200
        assert "Laboratorio de Sistemas Operativos: Nivel Inicial" in detail_res.text
        assert "noindex, nofollow" in detail_res.text


@pytest.mark.asyncio
async def test_laboratorio_so_inicial_detail_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos/laboratorio-sistemas-operativos-inicial")

    assert response.status_code == 200
    assert "Laboratorio de Sistemas Operativos: Nivel Inicial" in response.text
    assert "Sección A: Concepto de Sistema Operativo" in response.text
    assert "Sección C: Terminal, Archivos y Arranque" in response.text


@pytest.mark.asyncio
async def test_laboratorio_so_inicial_lesson_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos/laboratorio-sistemas-operativos-inicial/funciones-estructura-so")

    assert response.status_code == 200
    assert "Funciones y estructura de un sistema operativo" in response.text
    assert "Micro-desafío práctico" in response.text


@pytest.mark.asyncio
async def test_laboratorio_so_intermedio_detail_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos/laboratorio-sistemas-operativos-intermedio")

    assert response.status_code == 200
    assert "Laboratorio de Sistemas Operativos: Nivel Intermedio" in response.text
    assert "Sección B: Memoria y Procesos" in response.text
    assert "Sección C: Impresión, Tipografías y Panel de Control" in response.text


@pytest.mark.asyncio
async def test_laboratorio_so_intermedio_lesson_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos/laboratorio-sistemas-operativos-intermedio/impresion-diferida-spool-cups")

    assert response.status_code == 200
    assert "La impresión diferida al procesamiento y el spool (CUPS)" in response.text
    assert "CUPS" in response.text


@pytest.mark.asyncio
async def test_laboratorio_so_avanzado_detail_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos/laboratorio-sistemas-operativos-avanzado")

    assert response.status_code == 200
    assert "Laboratorio de Sistemas Operativos: Nivel Avanzado" in response.text
    assert "Sección B: Seguridad" in response.text
    assert "Sección C: Arquitecturas y Sistemas de Archivos" in response.text


@pytest.mark.asyncio
async def test_laboratorio_so_avanzado_lesson_rendered():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/cursos/laboratorio-sistemas-operativos-avanzado/sistemas-abiertos-vs-propietarios")

    assert response.status_code == 200
    assert "Sistemas abiertos vs cerrados/propietarios: características y comparación" in response.text
    assert "Propietario" in response.text


@pytest.mark.asyncio
async def test_sitemap_excludes_academic_laboratorio_so_courses():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        response = await ac.get("/sitemap.xml")

    assert response.status_code == 200
    assert "https://datamaq.com.ar/cursos/laboratorio-sistemas-operativos-inicial" not in response.text
    assert "https://datamaq.com.ar/cursos/laboratorio-sistemas-operativos-intermedio" not in response.text
    assert "https://datamaq.com.ar/cursos/laboratorio-sistemas-operativos-avanzado" not in response.text
