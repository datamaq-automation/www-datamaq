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

EXCEPCIONES: tuple[Excepcion, ...] = (
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/application/chat/chat_mapper.py",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/application/content/content_dto.py",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/application/content/data_service.py",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/application/content/editorial_dto.py",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/application/content/editorial_loader.py",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/application/content/markdown_parser.py",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/application/content/pricing_dto.py",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/application/content/pricing_service.py",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/application/leads/lead_dto.py",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/application/leads/outbox_processor.py",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/application/lms/course_dto.py",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/application/lms/course_mapper.py",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/application/lms/lms_loader.py",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/application/seo/landing_dto.py",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/application/seo/seo_dto.py",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/application/seo/seo_loader.py",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/infrastructure/external/turnstile_verifier.py",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/infrastructure/fastapi/csp.py",
        motivo="Pieza web sin lugar en el árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/infrastructure/fastapi/metrics.py",
        motivo="Pieza web sin lugar en el árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/infrastructure/fastapi/middleware.py",
        motivo="Pieza web sin lugar en el árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/infrastructure/fastapi/utils/lastmod.py",
        motivo="Pieza web sin lugar en el árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/infrastructure/fastapi/utils/red.py",
        motivo="Pieza web sin lugar en el árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/infrastructure/fastapi/utils/seo.py",
        motivo="Pieza web sin lugar en el árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/infrastructure/persistence/mysql/__init__.py",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/infrastructure/persistence/mysql/lead_repository_mysql.py",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="src/infrastructure/persistence/mysql/models.py",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="tests/arbol_js.py",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="tests/fixtures/casos/reemplazo-de-prueba/caso.yaml",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="tests/fixtures/casos/reemplazo-incompleto/caso.yaml",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="tests/frontend/js/cargar.mjs",
        motivo="Pendiente de mover al árbol canónico.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_arbol_canonico",
        ruta="tests/sitemap_datos.py",
        motivo="Pendiente de mover al árbol canónico.",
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
        ruta="static/css/WhatsappFab.css",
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
        ruta="templates/sitio/landings/calidad_energia.html",
        motivo="Cambiar estas reglas puede alterar lo que se ve.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_css_reglas",
        ruta="templates/sitio/landings/eficiencia_energetica.html",
        motivo="Cambiar estas reglas puede alterar lo que se ve.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_css_reglas",
        ruta="templates/sitio/landings/obras_montaje.html",
        motivo="Cambiar estas reglas puede alterar lo que se ve.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_css_reglas",
        ruta="templates/sitio/landings/planos_electricos.html",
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
        regla="test_css_reglas",
        ruta="templates/sitio/partials/formulario_contacto.html",
        motivo="Cambiar estas reglas puede alterar lo que se ve.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_js_html_reglas",
        ruta="templates/sitio/cursos/lesson.html",
        motivo="Pendiente de pasar los manejadores y scripts en línea a JS.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_js_html_reglas",
        ruta="templates/sitio/landings/adquisicion_datos_produccion.html",
        motivo="Pendiente de pasar los manejadores y scripts en línea a JS.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_js_html_reglas",
        ruta="templates/sitio/landings/calidad_energia.html",
        motivo="Pendiente de pasar los manejadores y scripts en línea a JS.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_js_html_reglas",
        ruta="templates/sitio/landings/eficiencia_energetica.html",
        motivo="Pendiente de pasar los manejadores y scripts en línea a JS.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_js_html_reglas",
        ruta="templates/sitio/landings/obras_montaje.html",
        motivo="Pendiente de pasar los manejadores y scripts en línea a JS.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_js_html_reglas",
        ruta="templates/sitio/landings/planos_electricos.html",
        motivo="Pendiente de pasar los manejadores y scripts en línea a JS.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_js_html_reglas",
        ruta="templates/sitio/landings/telemetria_industrial.html",
        motivo="Pendiente de pasar los manejadores y scripts en línea a JS.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_js_html_reglas",
        ruta="templates/sitio/partials/head.html",
        motivo="Pendiente de pasar los manejadores y scripts en línea a JS.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_js_html_reglas",
        ruta="templates/sitio/partials/scripts.html",
        motivo="Pendiente de pasar los manejadores y scripts en línea a JS.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_convenciones_scripts_shell",
        ruta="run.sh",
        motivo="Pendiente de adaptar a la convención.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_convenciones_scripts_shell",
        ruta="scripts/deploy-server.sh",
        motivo="Lo usa el despliegue: no se toca hasta después del release.",
        issue=ISSUE_271,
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
        regla="test_deploy_sin_config_real_ni_secretos",
        ruta="deploy/watchdog_leads.service",
        motivo="Pendiente de convertir en plantilla .ejemplo.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_deploy_sin_config_real_ni_secretos",
        ruta="deploy/watchdog_leads.timer",
        motivo="Pendiente de convertir en plantilla .ejemplo.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_links_relativos_existen_sin_file_ni_anclas_de_linea",
        ruta="data/core/cursos/entende-tu-factura-energia/lecciones/leccion-1-que-se-paga.md",
        motivo="Falso positivo: son rutas del sitio, no archivos.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_links_relativos_existen_sin_file_ni_anclas_de_linea",
        ruta="data/core/cursos/entende-tu-factura-energia/lecciones/leccion-2-potencia-contratada.md",
        motivo="Falso positivo: son rutas del sitio, no archivos.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_links_relativos_existen_sin_file_ni_anclas_de_linea",
        ruta="data/core/cursos/ia-mcp-skills-productividad/lecciones/leccion-3-configuracion-practica.md",
        motivo="Falso positivo: son rutas del sitio, no archivos.",
        issue=ISSUE_270,
    ),
    Excepcion(
        regla="test_links_relativos_existen_sin_file_ni_anclas_de_linea",
        ruta="data/core/cursos/opencode-profundizacion/lecciones/leccion-3-headless-ci-cd.md",
        motivo="Falso positivo: son rutas del sitio, no archivos.",
        issue=ISSUE_270,
    ),
)
