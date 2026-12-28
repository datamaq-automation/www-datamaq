"""tests/excepciones.py — Excepciones declaradas a las reglas del spec (regla 9)."""
# SPDX-License-Identifier: AGPL-3.0-or-later

from dataclasses import dataclass


@dataclass(frozen=True)
class Excepcion:
    regla: str
    ruta: str
    motivo: str
    issue: str


ISSUE_270 = "https://github.com/datamaq-automation/0-datamaq-orquestador/issues/270"
ISSUE_271 = "https://github.com/datamaq-automation/0-datamaq-orquestador/issues/271"
ISSUE_358 = "https://github.com/datamaq-automation/0-datamaq-orquestador/issues/358"

EXCEPCIONES: tuple[Excepcion, ...] = (
    Excepcion(
        regla="test_arbol_canonico",
        ruta="tests/fixtures/casos/reemplazo-de-prueba/caso.yaml",
        motivo="Datos de prueba; el árbol solo admite .py en tests/.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="tests/fixtures/casos/reemplazo-incompleto/caso.yaml",
        motivo="Datos de prueba; el árbol solo admite .py en tests/.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="tests/frontend/js/cargar.mjs",
        motivo="Cargador de las pruebas JS, no es una prueba.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_css_reglas",
        ruta="static/css/CookieBanner.css",
        motivo="Cambiar estas reglas puede alterar lo que se ve.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_css_reglas",
        ruta="static/css/HomePage.css",
        motivo="Cambiar estas reglas puede alterar lo que se ve.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_css_reglas",
        ruta="static/css/LegalPage.css",
        motivo="Cambiar estas reglas puede alterar lo que se ve.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_css_reglas",
        ruta="static/css/Flotantes.css",
        motivo="Cambiar estas reglas puede alterar lo que se ve.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_css_reglas",
        ruta="static/css/cursos.css",
        motivo="Cambiar estas reglas puede alterar lo que se ve.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_css_reglas",
        ruta="static/css/index.css",
        motivo="Archivo generado.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_css_reglas",
        ruta="static/css/src/critical.css",
        motivo="Cambiar estas reglas puede alterar lo que se ve.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_css_reglas",
        ruta="static/css/src/input.css",
        motivo="Cambiar estas reglas puede alterar lo que se ve.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_css_reglas",
        ruta="static/css/useContactPageActions.css",
        motivo="Cambiar estas reglas puede alterar lo que se ve.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_css_reglas",
        ruta="templates/sitio/cursos/detail.html",
        motivo="Cambiar estas reglas puede alterar lo que se ve.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_css_reglas",
        ruta="templates/sitio/cursos/instructor.html",
        motivo="Cambiar estas reglas puede alterar lo que se ve.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_css_reglas",
        ruta="templates/sitio/cursos/lesson.html",
        motivo="Cambiar estas reglas puede alterar lo que se ve.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_css_reglas",
        ruta="templates/sitio/index.html",
        motivo="Cambiar estas reglas puede alterar lo que se ve.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_css_reglas",
        ruta="templates/sitio/partials/components/contact_form.html",
        motivo="Cambiar estas reglas puede alterar lo que se ve.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_css_reglas",
        ruta="templates/sitio/partials/components/dock.html",
        motivo="Cambiar estas reglas puede alterar lo que se ve.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_css_reglas",
        ruta="templates/sitio/partials/components/hero.html",
        motivo="Cambiar estas reglas puede alterar lo que se ve.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_css_reglas",
        ruta="templates/sitio/partials/components/profile.html",
        motivo="Cambiar estas reglas puede alterar lo que se ve.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_css_reglas",
        ruta="templates/sitio/partials/components/single_step_contact_form.html",
        motivo="Cambiar estas reglas puede alterar lo que se ve.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_css_reglas",
        ruta="templates/sitio/partials/critical_css.html",
        motivo="Archivo generado.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_js_html_reglas",
        ruta="templates/sitio/partials/head.html",
        motivo="Configuración y arranque de medición en línea: moverlos cambia el orden de carga.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_js_html_reglas",
        ruta="templates/sitio/partials/scripts.html",
        motivo="Configuración y arranque de medición en línea: moverlos cambia el orden de carga.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_convenciones_scripts_shell",
        ruta="scripts/generar_sitio.sh",
        motivo="Lo usa el despliegue: no se toca hasta después del release.",
        issue=ISSUE_271,
    ),
    Excepcion(
        regla="test_convenciones_scripts_shell",
        ruta="scripts/quality_gate.sh",
        motivo="Lo usa el despliegue: no se toca hasta después del release.",
        issue=ISSUE_271,
    ),
    Excepcion(
        regla="test_no_any_and_no_bare_collections",
        ruta="src/infrastructure/composicion/segundo_plano.py",
        motivo="Parámetros de Coroutine que no se usan.",
        issue=ISSUE_358,
    ),
    Excepcion(
        regla="test_no_any_and_no_bare_collections",
        ruta="src/infrastructure/fastapi/app.py",
        motivo="Cuerpos JSON y respuestas de formas distintas.",
        issue=ISSUE_358,
    ),
    Excepcion(
        regla="test_no_any_and_no_bare_collections",
        ruta="src/infrastructure/fastapi/routers/asistente/api.py",
        motivo="Cuerpos JSON y respuestas de formas distintas.",
        issue=ISSUE_358,
    ),
    Excepcion(
        regla="test_no_any_and_no_bare_collections",
        ruta="src/infrastructure/fastapi/routers/chat_routes.py",
        motivo="Cuerpos JSON y respuestas de formas distintas.",
        issue=ISSUE_358,
    ),
    Excepcion(
        regla="test_no_any_and_no_bare_collections",
        ruta="src/infrastructure/fastapi/routers/contact_routes.py",
        motivo="Cuerpos JSON y respuestas de formas distintas.",
        issue=ISSUE_358,
    ),
    Excepcion(
        regla="test_no_any_and_no_bare_collections",
        ruta="src/infrastructure/fastapi/routers/main_routes.py",
        motivo="Contexto de plantillas: diccionario heterogéneo que arma cada página.",
        issue=ISSUE_358,
    ),
    Excepcion(
        regla="test_no_any_and_no_bare_collections",
        ruta="src/infrastructure/fastapi/utils/red.py",
        motivo="Lee un YAML sin esquema.",
        issue=ISSUE_358,
    ),
    Excepcion(
        regla="test_no_any_and_no_bare_collections",
        ruta="src/infrastructure/persistence/repositories/esperas_repository.py",
        motivo="Filas y sentencias de SQLAlchemy sin tipo propio.",
        issue=ISSUE_358,
    ),
    Excepcion(
        regla="test_no_any_and_no_bare_collections",
        ruta="src/infrastructure/persistence/repositories/largos.py",
        motivo="Filas y sentencias de SQLAlchemy sin tipo propio.",
        issue=ISSUE_358,
    ),
    Excepcion(
        regla="test_no_any_and_no_bare_collections",
        ruta="src/infrastructure/persistence/repositories/lead_repository_mysql.py",
        motivo="Filas y sentencias de SQLAlchemy sin tipo propio.",
        issue=ISSUE_358,
    ),
    Excepcion(
        regla="test_no_any_and_no_bare_collections",
        ruta="src/infrastructure/plantillas/ctx_cursos.py",
        motivo="Contexto de plantillas: diccionario heterogéneo que arma cada página.",
        issue=ISSUE_358,
    ),
    Excepcion(
        regla="test_no_any_and_no_bare_collections",
        ruta="src/infrastructure/plantillas/ctx_editorial.py",
        motivo="Contexto de plantillas: diccionario heterogéneo que arma cada página.",
        issue=ISSUE_358,
    ),
    Excepcion(
        regla="test_no_any_and_no_bare_collections",
        ruta="src/infrastructure/plantillas/ctx_seo.py",
        motivo="Contexto de plantillas: diccionario heterogéneo que arma cada página.",
        issue=ISSUE_358,
    ),
    Excepcion(
        regla="test_no_any_and_no_bare_collections",
        ruta="src/infrastructure/plantillas/ctx_sitio.py",
        motivo="Contexto de plantillas: diccionario heterogéneo que arma cada página.",
        issue=ISSUE_358,
    ),
    Excepcion(
        regla="test_no_any_and_no_bare_collections",
        ruta="src/infrastructure/plantillas/generador.py",
        motivo="Contexto de plantillas: diccionario heterogéneo que arma cada página.",
        issue=ISSUE_358,
    ),
    Excepcion(
        regla="test_no_any_and_no_bare_collections",
        ruta="src/infrastructure/plantillas/motor.py",
        motivo="Contexto de plantillas: diccionario heterogéneo que arma cada página.",
        issue=ISSUE_358,
    ),
    Excepcion(
        regla="test_no_any_and_no_bare_collections",
        ruta="src/infrastructure/plantillas/sitemap.py",
        motivo="Contexto de plantillas: diccionario heterogéneo que arma cada página.",
        issue=ISSUE_358,
    ),
    Excepcion(
        regla="test_no_any_and_no_bare_collections",
        ruta="src/infrastructure/plantillas/urls_seo.py",
        motivo="Recibe la URL y los parámetros de Starlette sin depender de él.",
        issue=ISSUE_358,
    ),
)
