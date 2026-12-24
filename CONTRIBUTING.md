# Cómo contribuir a www-datamaq

Este repo sigue **Git Flow simplificado** con tres ambientes:

| Rama | Ambiente | Quién la despliega |
|---|---|---|
| `develop` | Staging `https://www-dev.datamaq.com.ar` (no público, sin analítica, `noindex`) | `deploy-staging.yml`, **automático** con cada push a `develop` (el merge de un PR incluido; PR #9) y también a mano (`workflow_dispatch`) |
| `main` | Producción `https://datamaq.com.ar` | El dueño, con los botones de GitHub (`deploy.yml`, solo `workflow_dispatch`); DevOps como respaldo. Ver «Release a producción» |

Decisiones: `decisions/2026-10-21_www-develop-y-staging-www-dev.md` y `decisions/2026-10-27_ci-solo-en-pr-a-main.md` (repo padre).

## Flujo: develop → www-dev → release/AAAA-MM-DD → main

1. **Ramas de trabajo** desde `develop`: `feat/issue-<N>-<slug>`, `fix/issue-<N>-<slug>`, `chore/issue-<N>-<slug>`. Nunca commitear directo a `develop` ni a `main`.
2. **Pull request hacia `develop`**. Cada PR referencia su Issue con `Closes #<N>`. **El PR a `develop` dispara el CI (`ci-pr.yml`) en runners estándar `ubuntu-latest` de GitHub Actions**: antes de pushear se corre el gauntlet local (`./scripts/quality_gate.sh`), y el PR se mergea solo con el check en verde (`gh pr checks`). Los PRs desde forks requieren aprobación previa del mantenedor antes de ejecutar CI.
3. **Merge a `develop`**: despliega staging automáticamente (`deploy-staging.yml` corre con cada push a `develop`, PR #9), si `STAGING_ENABLED=true`.
4. **Revisión del copy en `www-dev`**. Antes de pedirle al dueño la aprobación del copy (o de cualquier texto que vea el cliente), la sesión:
   1. toma el run de `deploy-staging.yml` que disparó el merge (o lo dispara a mano con `workflow_dispatch` desde `develop`);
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

   Si el release necesita un arreglo, va a `develop` por su PR y se vuelve a crear la rama. En el cuerpo del PR, la política CI-8 puede pedir `Tamaño justificado: <motivo>` y, si el release junta tooling y producto, `Capas justificadas: <motivo>`. El PR dispara CI (`ci-pr.yml`) y se mergea solo en verde. Ese merge **no** despliega: el deploy a producción lo lanza el dueño desde GitHub (ver «Release a producción»).

Reglas:
- No hacer `force push` a `develop` ni a `main`.
- No mergear un PR a `main` sin que el CI del PR esté en verde.
- Staging no es público: no contiene IDs de GA4, Clarity ni Google Ads, así que sus visitas y formularios no llegan a métricas ni a leads reales.

## Release a producción

Producción sale de **tres botones de GitHub, todos del dueño**. Decisión: `decisions/2026-12-14_release-www-desde-boton-de-github.md` (repo padre), que modifica `decisions/2026-11-21_deploys-manuales-por-devops.md` para este repo.

1. **Merge** del PR `release/AAAA-MM-DD` → `main`, con el CI del PR en verde (`gh pr checks`). La rama de release la crea una sesión desde `develop` actualizado (ver el paso 5 del flujo).
2. **Actions → «CD Deploy» → Run workflow**, eligiendo `main`. Desde otra rama, el job `deploy` corta antes de tocar el VPS.
3. **Review deployments → Approve** en el entorno `production`. Sin esa aprobación el job no accede a los secretos de despliegue.

El job corre el quality gate, despliega con `scripts/deploy-server.sh` (migraciones Alembic, verificación de importación, generación atómica del sitio estático en `public.nuevo/` → validación de `index.html`, `404.html`, `sitemap.xml`, landing, `BASE_URL` y `noindex` → `mv` a `public/`, reinicio, health local con regeneración en rollback, `x-commit-sha` y purga de Cloudflare) y después verifica desde afuera que `https://datamaq.com.ar/` responde con `x-commit-sha` igual al commit desplegado: hasta 6 intentos, cada 10 s. Si no coincide, el run falla con «desplegado; decidir rollback»: el código ya está en el VPS y hay que decidir si se revierte.

**Respaldo:** si el workflow falla o hace falta un rollback, DevOps despliega o revierte a mano en `datamaq-vps`, con la confirmación del dueño para cada comando de escritura o de `sudo`.

No se usa tag anotado como compuerta (a diferencia de `www-madypack`): GitHub no los crea desde la web. La trazabilidad la dan el run y la cabecera `x-commit-sha`.

## CI en la nube

| Workflow | Se dispara con | Qué hace |
|---|---|---|
| `ci-pr.yml` | PR hacia `develop` y `main` (CI-2) | Quality gate (contenido, CSS, ruff, pyright, cobertura ≥ 85 %) |
| `deploy-staging.yml` | `push` a `develop` y `workflow_dispatch` | Quality gate + deploy a `www-dev` (si `STAGING_ENABLED=true`) |
| `deploy.yml` | Solo `workflow_dispatch` sobre `main`, con aprobación en `production` | Quality gate + deploy a producción + verificación de `x-commit-sha` desde afuera |

Los PR a `develop` y a `main` disparan CI en runners estándar `ubuntu-latest` de GitHub Actions (`ci-pr.yml`). Los PRs de contribuyentes externos/forks requieren aprobación del mantenedor para ejecutar workflows. El push directo a `develop` no dispara CI: `develop` se valida con el gauntlet local antes de cada push, y el PR a `develop` es el punto donde corre el check.

## Gauntlet local antes de cada push

```bash
./scripts/quality_gate.sh                   # completo, lo mismo que el CI (contenido, CSS, ruff, tipos de Python y JS, tests, navegador y cobertura >= 85 %)
./scripts/quality_gate.sh --tests-rapidos   # mientras programás: controles estáticos y tests sin HTTP ni navegador
./scripts/quality_gate.sh --fast            # solo controles estáticos
```
### Dónde va cada prueba
| Carpeta | Qué prueba | Ejemplo |
|---|---|---|
| `tests/unit` | Una pieza sola, sin red ni disco compartido | El horario de atención |
| `tests/integration` | Varias piezas juntas, con base o API simulada | Un repositorio con SQLite |
| `tests/e2e` | La aplicación completa por HTTP, sin navegador | Que `/contact` responda 200 |
| `tests/e2e/navegador` | Lo que ve y toca una persona, en Chrome | Que nada tape un botón |

Que el HTML tenga la clase correcta no prueba que el botón se pueda tocar: lo que depende del diseño va en `navegador`. Las violaciones conocidas están en `CONOCIDAS` (`test_paginas.py`), cada una con su Issue; al corregir una, el test obliga a borrarla.

Para que git corra el gauntlet rápido en cada push y bloquee el push directo a `main`, activá los hooks del repo una sola vez:

```bash
git config core.hooksPath .githooks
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

## Bot de atención con Chatwoot

El bot atiende el primer contacto del chat y está apagado si falta cualquiera de las cuatro variables. Detalle en `specs/bot-chatwoot.md`.

Variables de entorno (en el `.env` de cada entorno, nunca en git):

| Variable | Qué es |
|---|---|
| `CHATWOOT_API_URL` | URL base de Chatwoot, desde donde llega el servidor de www |
| `CHATWOOT_ACCOUNT_ID` | id de la cuenta |
| `CHATWOOT_BOT_TOKEN` | token de acceso del agent bot |
| `CHATWOOT_WEBHOOK_SECRET` | secreto del agent bot, con el que Chatwoot firma el webhook |

Lo que DevOps crea **por entorno** (producción, staging y local; un agent bot por inbox):
1. Un agent bot con la URL del webhook de ese entorno, `https://<host>/integraciones/chatwoot/webhook`, y copiar su token y su secreto a las variables de arriba.
2. Asignar el agent bot al inbox «Website» del entorno. Las conversaciones nuevas quedan `pending` mientras atiende el bot.
3. Las etiquetas `linea-electronica-industrial`, `linea-limpieza-condensadores-aa`, `linea-control-demanda`, `linea-factor-potencia`, `linea-instalacion-powermeter`, `linea-calidad-energia`, `linea-banco-capacitores`, `linea-otra` y `fuera-de-alcance`. El bot no las crea; si falta una, lo registra y deriva igual.
4. Que Chatwoot llegue por red al servidor de www, y www a Chatwoot (`CHATWOOT_API_URL`).

Si el bot falla después de recibir un mensaje, reintenta lo transitorio, pasa la conversación a «abierta» y manda un correo a `NOTIFICATION_EMAIL` con el número de conversación y el tipo de error. Al arrancar con el chat encendido comprueba token y canal: buscar `[Chat] CONFIGURACIÓN` en el registro. Que la cuenta exista, el secreto del webhook y el robot asignado al canal se comprueban con el primer mensaje.

Prueba local con ngrok:
```bash
uvicorn src.infrastructure.fastapi.app:app --port 8000
ngrok http 8000
```
En el agent bot del inbox local, usar `https://<subdominio>.ngrok-free.app/integraciones/chatwoot/webhook`. Con las variables definidas en tu `.env` local, escribir en el widget y mirar el log: el bot responde, guarda los datos en los atributos de la conversación y, al terminar, la pasa a `open` y registra el lead con origen `chat`. Sin firma válida el webhook responde 401.

### Tasa de contención

El bot registra una línea por mensaje con la conversación, si se derivó y los ids de las preguntas que contestó; nunca el texto. Con eso se mide cuántas conversaciones no necesitaron una persona:

```bash
journalctl -u <servicio> --since "7 days ago" | python3 -m src.infrastructure.cli.medir_contencion
```

Mirar siempre también las **abandonadas**: si suben junto con la contención, el bot no está resolviendo, la gente se está yendo.

## Canal de los botones de contacto (`ES_WHATSAPP`)

`true` (por defecto, también vacío o ausente): WhatsApp. `false`: chat de Chatwoot, con caída a WhatsApp si el widget no está configurado o no carga. Solo valen `true` y `false` en minúsculas; otro valor, o `CTA_CANAL` todavía definida, impiden arrancar (`deploy-server.sh` lo detecta antes de reiniciar).

`public/` es HTML pregenerado: **cambiar la variable exige regenerarlo y reiniciar**. Reiniciar solo cambia `llms*.txt` y deja las páginas como estaban. En el directorio de la aplicación:

```bash
./scripts/generar_sitio.sh          # lee .env
sudo systemctl restart <servicio>   # en la VPS lo corre DevOps, con la confirmación del dueño
```

## Precios de venta

Los precios de venta viven en la tabla `precios_venta` de la base de la web, y la única forma de leerlos es `ConsultarPrecio` (`src/application/precios/`). Sin precio vigente y publicable, responde «A cotizar». Ningún importe va en el repositorio, los tests ni los commits, y no se cargan costos ni márgenes.

El CSV se guarda fuera del repositorio, con estas columnas exactas:

```text
codigo,descripcion,unidad,importe,vigente_desde,vigente_hasta,publicable
```

`importe` va sin separador de miles y con punto decimal. `vigente_hasta` puede quedar vacío. `publicable` vacío es «no».

```bash
python3 -m src.infrastructure.cli.cargar_precios <lista.csv> --autor "<nombre>"            # simula
python3 -m src.infrastructure.cli.cargar_precios <lista.csv> --autor "<nombre>" --aplicar  # guarda
```

La carga solo agrega filas: el precio anterior queda guardado. Antes del primer uso en cada entorno hay que aplicar la migración `11_add_precios_venta` (`alembic upgrade head`).

## Conservación de consultas: anonimización y conversión

Plazos (decisión del dueño, 2026-12-20): las consultas no convertidas en trabajo se anonimizan a los 24 meses del último contacto; las convertidas se conservan 10 años. Detalle en `specs/conservacion-leads.md`.

Comandos (desde la raíz de la app, con su `.env`; solo imprimen conteos):
```bash
python3 -m src.infrastructure.cli.anonimizar_leads --dry-run     # cuenta lo que se anonimizaría, sin tocar nada
python3 -m src.infrastructure.cli.anonimizar_leads               # anonimiza
python3 -m src.infrastructure.cli.marcar_convertida --id <id-del-lead>
python3 -m src.infrastructure.cli.marcar_convertida --email <correo> [--fecha AAAA-MM-DD]
```
Marcar la consulta como convertida (presupuesto aceptado, orden o factura) **antes** de que cumpla 24 meses: una ya anonimizada no se puede marcar.

**Lo que crea DevOps en la VPS** (el timer no se programa desde el repo):
1. Aplicar la migración `10_add_lead_retention` (`alembic upgrade head`) en cada entorno **antes** de habilitar el timer. No afecta a `/ready` ni a los INSERT, así que puede ir antes o después del release.
2. Un timer de systemd mensual (el día 1 a las 04:50, después del respaldo) que corra `src/infrastructure/cli/anonimizar_leads.py --dry-run` como el usuario `datamaq`, en la carpeta de la app y con su `.env`, manteniendo `--dry-run` fijo hasta que el dueño apruebe el modo real.
3. Que el timer avise por Telegram todos los meses aunque el conteo sea 0, sin pegar líneas de log con datos.

## CSS: capas, tokens y dónde va cada cosa

El orden de capas es `theme, base, components, utilities`, de menor a mayor prioridad (`static/css/src/input.css`).
Una utilidad como `tw:hidden` le gana siempre a un componente. **Todo el CSS propio va en `@layer components`**:
lo que queda fuera de una capa le gana a todas, sin importar la especificidad, y vuelve invisible el error.

- Un token (`--dm-*`) se define en `tokens.css` solo si alguien lo usa.
- Un componente toma su estilo de su clase, no de un atributo ni de dónde está ubicado.
- Los botones se definen una sola vez, en `critical.css`.

`tests/unit/test_tokens_css.py` falla si hay reglas fuera de capa, tokens sin uso o sin definir, o atributos `data-v-*`.

## Clases de Tailwind: el prefijo `tw:` va primero

Con Tailwind v4 y el prefijo `tw:`, la variante va **después** del prefijo: `tw:hover:underline`,
`tw:focus:border-dm-accent-orange`, `tw:sm:grid-cols-2`, `tw:group-open:rotate-180`. La forma
`hover:tw:underline` no genera ningún CSS y falla en silencio: la clase queda en el HTML y no hace nada
(se descubrió en #262: 372 clases de foco, 30 de hover y 3 breakpoints nunca se habían aplicado).
`tests/unit/test_prefijo_tailwind.py` recorre `templates/` y `static/js/` y falla con el archivo y la línea.

El foco visible lo da la regla global `:focus-visible` (contorno naranja de 2 px, en `critical.css` e
`input.css`): no hace falta repetirlo con `focus-visible:ring-*` en cada enlace, y combinarlo con un anillo
agrega un halo blanco y un contorno doble.

## IndexNow: envío manual después de publicar

IndexNow avisa a Bing y Yandex de las URLs nuevas o modificadas (issue #261). El sitio ya está verificado en Bing Webmaster Tools. La clave es pública por diseño del protocolo: vive en `data/config/indexnow.yaml` y la app la sirve en `https://datamaq.com.ar/<clave>.txt`.

El envío **no corre en CD**: integrarlo al workflow cambia un proceso compartido y pasa primero por `decisions/`. Se dispara a mano, después de que el deploy quedó verificado:

```bash
# Dry-run (default): muestra las URLs y el payload, sin llamadas de red
python3 scripts/indexnow_submit.py https://datamaq.com.ar/landing/control-demanda
python3 scripts/indexnow_submit.py --desde-sitemap --desde-fecha 2026-12-20

# Envío real: un solo POST a api.indexnow.org
python3 scripts/indexnow_submit.py --desde-sitemap --desde-fecha 2026-12-20 --enviar
```

- Sin `--enviar` no hay llamada de red.
- `--desde-sitemap` exige `--desde-fecha`: sin fecha, el envío sería el sitio entero.
- Solo acepta `https://datamaq.com.ar/...`, hasta 10.000 URLs por ejecución y sin reintentos automáticos.
- Las notas de release viven en el cuerpo del PR de release (el repo no tiene CHANGELOG). Ahí se anota el envío de IndexNow posterior al deploy, con la fecha del release.

## Licencia y Developer Certificate of Origin (DCO)

El código se publica bajo la **GNU Affero General Public License v3.0 o posterior** (`AGPL-3.0-or-later`, ver `LICENSE`). Al contribuir, aceptás que tu aporte se distribuya bajo esa licencia. Los textos, cursos, imágenes y la marca no están cubiertos: ver `README.md` y `TRADEMARKS.md`.

No se pide un CLA. Cada commit **debe** llevar la línea `Signed-off-by`, que certifica el [Developer Certificate of Origin 1.1](https://developercertificate.org/): que escribiste el cambio, o que tenés derecho a aportarlo, bajo la licencia del proyecto. Se agrega con `git commit -s`, y el nombre y el email tienen que coincidir con los del autor del commit. Todavía no hay un control automático en CI.
