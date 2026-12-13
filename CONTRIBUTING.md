# Cómo contribuir a www-datamaq

Este repo sigue **Git Flow simplificado** con tres ambientes:

| Rama | Ambiente | Quién la despliega |
|---|---|---|
| `develop` | Staging `https://www-dev.datamaq.com.ar` (no público, sin analítica, `noindex`) | `deploy-staging.yml`, **a mano** (`workflow_dispatch`) |
| `main` | Producción `https://datamaq.com.ar` | DevOps, a mano en `datamaq-vps`, con confirmación del dueño (no se dispara con push; ver `deploy.yml` abajo) |

Decisiones: `decisions/2026-10-21_www-develop-y-staging-www-dev.md` y `decisions/2026-10-27_ci-solo-en-pr-a-main.md` (repo padre).

## Flujo: develop → www-dev → release/AAAA-MM-DD → main

1. **Ramas de trabajo** desde `develop`: `feat/issue-<N>-<slug>`, `fix/issue-<N>-<slug>`, `chore/issue-<N>-<slug>`. Nunca commitear directo a `develop` ni a `main`.
2. **Pull request hacia `develop`**. Cada PR referencia su Issue con `Closes #<N>`. **El PR a `develop` dispara el CI (`ci-pr.yml`) en runners estándar `ubuntu-latest` de GitHub Actions**: antes de pushear se corre el gauntlet local (`./scripts/quality_gate.sh`), y el PR se mergea solo con el check en verde (`gh pr checks`). Los PRs desde forks requieren aprobación previa del mantenedor antes de ejecutar CI.
3. **Merge a `develop`**: no despliega staging automáticamente.
4. **Revisión del copy en `www-dev`**. Antes de pedirle al dueño la aprobación del copy (o de cualquier texto que vea el cliente), la sesión:
   1. dispara `deploy-staging.yml` a mano (`workflow_dispatch` desde `develop`);
   2. espera a que el run termine en verde;
   3. verifica que el header `x-commit-sha` de `https://www-dev.datamaq.com.ar/` coincide con el commit de `develop` que se quiere revisar:
      ```bash
      curl -sI https://www-dev.datamaq.com.ar/ | grep -i x-commit-sha
      git rev-parse --short develop
      ```
   Recién con el SHA verificado se pide la aprobación.
5. **Release a `main`** lo autoriza el dueño. El PR a `main` **sale de una rama temporal `release/AAAA-MM-DD` creada desde `develop`, nunca desde `develop`**: el repo borra la rama de origen al mergear y así se llegó a borrar `develop`. Decisión: `decisions/2026-12-11_release-desde-rama-release.md` (repo padre).

   ```bash
   git fetch origin
   git switch -c release/AAAA-MM-DD origin/develop
   git push -u origin release/AAAA-MM-DD
   gh pr create --base main --head release/AAAA-MM-DD
   ```

   Si el release necesita un arreglo, va a `develop` por su PR y se vuelve a crear la rama. En el cuerpo del PR, la política CI-8 puede pedir `Tamaño justificado: <motivo>` y, si el release junta tooling y producto, `Capas justificadas: <motivo>`. El PR dispara CI (`ci-pr.yml`) y se mergea solo en verde. Ese merge **no** despliega: el deploy a producción es manual, lo ejecuta DevOps en `datamaq-vps` con confirmación del dueño, y después se verifica (health, commit, migraciones). Decisión: `decisions/2026-11-21_deploys-manuales-por-devops.md` (repo padre).

Reglas:
- No hacer `force push` a `develop` ni a `main`.
- No mergear un PR a `main` sin que el CI del PR esté en verde.
- Staging no es público: no contiene IDs de GA4, Clarity ni Google Ads, así que sus visitas y formularios no llegan a métricas ni a leads reales.

## CI en la nube

| Workflow | Se dispara con | Qué hace |
|---|---|---|
| `ci-pr.yml` | PR hacia `develop` y `main` (CI-2) | Quality gate (contenido, CSS, ruff, pyright, cobertura ≥ 85 %) |
| `deploy-staging.yml` | `push` a `develop` y `workflow_dispatch` | Quality gate + deploy a `www-dev` (si `STAGING_ENABLED=true`) |
| `deploy.yml` | `push` a `main` y `workflow_dispatch` | Quality gate + deploy a producción |

Los PR a `develop` y a `main` disparan CI en runners estándar `ubuntu-latest` de GitHub Actions (`ci-pr.yml`). Los PRs de contribuyentes externos/forks requieren aprobación del mantenedor para ejecutar workflows. El push directo a `develop` no dispara CI: `develop` se valida con el gauntlet local antes de cada push, y el PR a `develop` es el punto donde corre el check.

## Gauntlet local antes de cada push

```bash
./scripts/quality_gate.sh        # gauntlet completo (contenido, CSS, ruff, pyright, tests y cobertura >= 85 %)
npm run typecheck:js             # si tocaste static/js/
```

## Staging: activación

`deploy-staging.yml` no corre hasta que se active el repo:

- Variable del repo `STAGING_ENABLED=true` (la pone el dueño).
- Variables `STAGING_REMOTE_DIR`, `STAGING_SERVICE_NAME` y `STAGING_HEALTH_URL`: las define DevOps al crear el servicio.
- Environment `staging` con los secrets SSH (`DEPLOY_SSH_KEY`, `DEPLOY_SSH_HOST`, `DEPLOY_SSH_PORT`, `DEPLOY_SSH_USER`).
- En el `.env` del VPS de staging: `NOINDEX_ALL=true`, sin `GOOGLE_ADS_ID`, `CLARITY_ID` ni `GA4_MEASUREMENT_ID`, y una base propia (`datamaq_leads_dev`).

## Commits

Conventional Commits en español, con el "por qué" en el cuerpo. Un commit por capa o por paso.

### `lastmod` del sitemap

El `<lastmod>` de cada URL es la fecha del último commit que tocó sus fuentes en `data/`.
Google lo usa solo si es preciso: cuenta el último cambio **significativo** (contenido
principal, datos estructurados o enlaces). Si un commit toca `data/` pero no cambia eso
(solo title o meta description, og:image, comentarios, formato, un refactor con el HTML
idéntico), agregá este trailer al final del mensaje:

```
Sitemap-Lastmod: ignorar
```

Para un commit ya hecho, agregá su hash completo a `data/config/sitemap_lastmod.yaml`.

## Licencia y Developer Certificate of Origin (DCO)

El código se publica bajo la **GNU Affero General Public License v3.0 o posterior** (`AGPL-3.0-or-later`, ver `LICENSE`). Al contribuir, aceptás que tu aporte se distribuya bajo esa licencia. Los textos, cursos, imágenes y la marca no están cubiertos: ver `README.md` y `TRADEMARKS.md`.

No se pide un CLA. Cada commit **debe** llevar la línea `Signed-off-by`, que certifica el [Developer Certificate of Origin 1.1](https://developercertificate.org/): que escribiste el cambio, o que tenés derecho a aportarlo, bajo la licencia del proyecto. Se agrega con `git commit -s`, y el nombre y el email tienen que coincidir con los del autor del commit. Todavía no hay un control automático en CI.
