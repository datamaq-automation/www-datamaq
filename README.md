# www-datamaq

Sitio web y plataforma técnica de **DataMaq** (*"Ingeniería de datos: de la planta a la oficina"*). Aplicación web Server-Side Rendered (SSR) construida con **FastAPI** y Python bajo Arquitectura Hexagonal / DDD. Gestiona la presencia comercial, prospección B2B hiperlocal en Zona Norte del GBA (Garín, Pilar, Escobar, Tigre, Campana, San Martín), catálogo de cursos técnicos (`/cursos`), y captura de leads con notificaciones instantáneas a Telegram y correo corporativo.

## 1. Estructura del Proyecto

* **[src/](src)**: Código fuente organizado en capas limpias (`domain`, `application`, `adapters`, `infrastructure`).
* **[data/](data)**: Archivos YAML y Markdown de contenido estático (servicios, cobertura, planes, cursos y lecciones).
* **[templates/sitio/](templates/sitio)**: Plantillas Jinja2 para la interfaz de usuario.
* **[static/](static)**: Hojas de estilo CSS (Critical CSS + Tailwind v4), JavaScript tipado con JSDoc y assets.
* **[tests/](tests)**: Pruebas unitarias, de integración y en navegador.
* **[docs/](docs)**: Guías y referencia técnica (ver [Documentación](#documentación)).

---

## 2. Inicio Rápido Local

### Requisitos Previos
* **Python 3.12 a 3.14** (el CI prueba las dos puntas) y **Node.js 22**.
* Linux o macOS, con `lsof`.
* **Google Chrome** o Chromium, para los tests de navegador.

### Configuración y Puesta en Marcha
1. Crear el archivo de entorno a partir del ejemplo. Alcanza para trabajar en local, sin claves:
   ```bash
   cp .env.example .env
   ```
2. Iniciar el servidor:
   ```bash
   ./run.sh
   ```
   Crea el entorno virtual `venv/`, instala `requirements.txt`, prepara la base SQLite local, genera el sitio en `public/` y arranca con recarga automática en `http://localhost:8001`. Para usar otro puerto: `./run.sh 8002`.

   Si el puerto lo ocupa un servidor anterior de este sitio, lo reemplaza. Si es otro programa, avisa y no lo toca.
3. Para programar y correr las pruebas, instalar también las herramientas de desarrollo:
   ```bash
   source venv/bin/activate
   pip install -r requirements-dev.txt
   npm ci
   ```

La base local se puede preparar sola con `python -m src.infrastructure.cli.preparar_base_local`. Funciona solo con un archivo SQLite; en staging y producción el esquema lo maneja Alembic.

---

## 3. Control de Calidad y Pruebas

Con el entorno activado (`source venv/bin/activate`):

```bash
./scripts/quality_gate.sh --tests-rapidos   # mientras programás: controles estáticos y tests sin navegador
./scripts/quality_gate.sh                   # antes de subir: todo, igual que el CI
pytest tests/unit                           # una carpeta o un archivo puntual
npm run build:css                           # después de tocar CSS o clases en las plantillas
```

Qué va en cada carpeta de `tests/` y las reglas para los PR están en [CONTRIBUTING.md](CONTRIBUTING.md).

---

## 4. Consultas y avisos

- **Formularios y chat:** cada consulta se guarda en la tabla `leads` junto con su aviso pendiente, en una sola operación. El aviso sale por correo y Telegram, y se reintenta si falla. Un envío repetido no crea otra consulta.
- **Clics en WhatsApp, correo o teléfono:** se registran y avisan por Telegram, nunca por correo.
- **Canales opcionales:** medición en GA4 desde el servidor y envío a `datamaq-hub`, si están configurados.

---

## Documentación

| Tema | Dónde |
|---|---|
| Cómo contribuir, publicar y probar | [CONTRIBUTING.md](CONTRIBUTING.md) |
| Chat de atención y botones de contacto | [docs/referencia/chat.md](docs/referencia/chat.md) |
| Consultas del formulario en Chatwoot (en curso) | [docs/specs/formulario-en-chatwoot.md](docs/specs/formulario-en-chatwoot.md) |
| Avisos de consultas y reintentos | [docs/referencia/avisos-de-consultas.md](docs/referencia/avisos-de-consultas.md) |
| Precios de venta | [docs/referencia/precios.md](docs/referencia/precios.md) |
| Conservación de las consultas | [docs/referencia/conservacion-de-datos.md](docs/referencia/conservacion-de-datos.md) |
| Marcas y contenidos | [docs/referencia/trademarks.md](docs/referencia/trademarks.md) |
| Avisar a los buscadores después de publicar | [docs/guias/indexnow.md](docs/guias/indexnow.md) |
| Archivos que se instalan en el servidor | [deploy/README.md](deploy/README.md) |

**Qué va en cada lugar:**

| Pregunta | Tipo | Dónde | Cuándo termina |
|---|---|---|---|
| ¿Por qué se eligió esto? | Decisión | `decisions/` del repo padre | No se edita: otra la reemplaza |
| ¿Qué se va a construir? | Spec | Carpeta `specs` de `docs/`, solo mientras está en curso | Al terminar, lo vigente pasa a `docs/` y la spec se borra |
| ¿Cómo se hace una tarea? | Guía | `docs/guias` | Se mantiene al día |
| ¿Cómo funciona hoy? | Referencia | `docs/referencia` | Se mantiene al día |
| ¿Qué falta hacer? | Issue | GitHub | Se cierra |

Hace falta una spec si el cambio toca varios repos, datos personales o un servicio externo. Para lo demás alcanzan el Issue y el PR. Cada tema tiene una sola página: las demás la enlazan.

---

## 5. Licencia

El **código** de este repositorio (Python, plantillas, CSS, JavaScript, scripts y configuración) se publica bajo la **GNU Affero General Public License v3.0 o posterior** (`AGPL-3.0-or-later`, ver [`LICENSE`](LICENSE)).

**No** están incluidos en esa licencia y quedan con **todos los derechos reservados**:

- Los textos editoriales y comerciales, cursos, lecciones, cuestionarios, guías y casos, estén en [`data/`](data), en las plantillas, en `static/llms*.txt` o en la documentación.
- Las imágenes.
- Los logotipos y la marca DataMaq (ver [`docs/referencia/trademarks.md`](docs/referencia/trademarks.md)).

Los componentes y las marcas de terceros conservan sus propias licencias y titulares.
