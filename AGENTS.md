# AGENTS.md — www-datamaq

Sitio público de DataMaq. El repo es **público**: no subas datos internos, personales, de clientes, importes ni rutas de una PC. Toda la comunicación y la documentación van en español.

## Dónde está cada cosa

- Cómo trabajar, probar, publicar y escribir commits: `CONTRIBUTING.md`. Si algo se contradice, vale ese archivo.
- Índice de documentación y qué va en cada lugar: `README.md`.
- Decisiones de negocio, prioridades y reparto de trabajos: repo padre (`decisions/`). No se copian acá.

## Arquitectura

Capas en `src/`, controladas por `scripts/verify_architecture.py` y las pruebas de `tests/`:

- `domain/`: solo librería estándar.
- `application/`: casos de uso y DTO, por contexto (`leads`, `chat`, `precios`, `content`, `lms`, `seo`, `asistente`).
- `adapters/`: gateways y presentadores.
- `infrastructure/`: FastAPI (`fastapi/routers/`), persistencia, plantillas, composición y comandos. Los endpoints no tienen lógica de negocio.

Las páginas se generan en `public/` con `./scripts/generar_sitio.sh`. Ninguna ruta pública renderiza en cada pedido.

## Contenido y precios

- Los textos viven en `data/`, no en Python ni en las plantillas. No cambies textos comerciales o legales sin la aprobación del dueño.
- **Ningún importe va en el repo.** Los precios de venta están en la base (`docs/referencia/precios.md`). Sin precio vigente se dice «A cotizar». No inventes valores.

## CSS y plantillas

- No edites a mano `templates/sitio/partials/critical_css.html` ni `static/css/index.css`: se generan con `npm run build:css`.
- En `style="..."`, Jinja solo puede dar valor a una variable CSS (`--nombre`).
- Dos avisos de VS Code son falsos: `css-semicolonexpected` en `static/css/src/input.css` y `propertyIgnoredDueToDisplay` en `static/css/index.css`.

## Antes de subir

`./scripts/quality_gate.sh`. El código nuevo lleva tipos explícitos. Las ramas salen de `develop` y vuelven por PR, con los checks en verde.

Staging: `.github/workflows/deploy-staging.yml` corre con cada push a `develop`. Compará `x-commit-sha` de `www-dev` con el commit esperado antes de pedir una revisión.

## Qué necesita al dueño

Permiso permanente del dueño (2026-12-28), hasta que lo retire por escrito. «Verificado» quiere decir que la sesión `0-datamaq-orquestador` revisó ese commit.

- **Sin preguntar:** integrar en `develop` y desplegar en staging, con los controles en verde y el commit verificado. Si algo falla, volvé a la versión anterior y avisá.
- **Sin preguntar:** abrir un PR a `main`.
- **Sin preguntar, solo si el despliegue queda esperando la aprobación del dueño en GitHub:** integrar a `main`, etiquetar y lanzar «CD Deploy» de un release verificado. Antes, comprobá que el entorno `production` siga exigiendo esa aprobación; si no la exige, no lo lances.
- **La aprobación en GitHub la da solo el dueño.** Ninguna sesión la da, aunque `gh` tenga permiso para hacerlo.

Necesita la confirmación del dueño en la sesión que ejecuta:

- Borrar, y cambiar claves o archivos `.env`.
- Tocar datos o servicios de producción fuera de ese despliegue. DevOps queda como respaldo.
- Gastar, y publicar textos comerciales o legales nuevos, incluidos los precios.
- La VPS y force push. No ejecutes `scripts/deploy-server.sh`. En la VPS, git corre como `datamaq`, nunca como `root`.

## Consultas y privacidad

- Las consultas se guardan en la tabla `leads`, y los avisos salen por correo y Telegram. Los clics avisan solo por Telegram.
- Nunca registres datos personales, el texto de un mensaje ni secretos.
- Plazos de conservación: `docs/referencia/conservacion-de-datos.md`.

## Al cerrar una tarea

Reportá a la sesión del repo padre (buscala con `ListAgents`), salvo que el dueño esté trabajando directo con vos. Decí qué comprobaste y qué no.
