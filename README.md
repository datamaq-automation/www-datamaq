# www-datamaq

Sitio web y plataforma técnica de **DataMaq** (*"Ingeniería de datos: de la planta a la oficina"*). Aplicación web Server-Side Rendered (SSR) construida con **FastAPI** y Python bajo Arquitectura Hexagonal / DDD. Gestiona la presencia comercial, prospección B2B hiperlocal en Zona Norte del GBA (Garín, Pilar, Escobar, Tigre, Campana, San Martín), catálogo de cursos técnicos (`/cursos`), y captura de leads con notificaciones instantáneas a Telegram y correo corporativo.

## 2. Estructura del Proyecto

* **[src/](src)**: Código fuente organizado en capas limpias (`domain`, `application`, `adapters`, `infrastructure`).
* **[data/](data)**: Archivos YAML y Markdown de contenido estático (servicios, cobertura, planes, cursos y lecciones).
* **[templates/sitio/](templates/sitio)**: Plantillas Jinja2 para la interfaz de usuario.
* **[static/](static)**: Hojas de estilo CSS (Critical CSS + Tailwind v4), JavaScript tipado con JSDoc y assets.
* **[tests/](tests)**: Pruebas unitarias, de integración y en navegador.

---

## 3. Inicio Rápido Local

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

## 4. Control de Calidad y Pruebas

Con el entorno activado (`source venv/bin/activate`):

```bash
./scripts/quality_gate.sh --tests-rapidos   # mientras programás: controles estáticos y tests sin navegador
./scripts/quality_gate.sh                   # antes de subir: todo, igual que el CI
pytest tests/unit                           # una carpeta o un archivo puntual
npm run build:css                           # después de tocar CSS o clases en las plantillas
```

Qué va en cada carpeta de `tests/` y las reglas para los PR están en [CONTRIBUTING.md](CONTRIBUTING.md).

---

## 5. Captura de Leads y Gobernanza de Contactos (Roundcube SSOT)

La plataforma implementa un pipeline desacoplado y resiliente para la gestión de prospectos y eventos de interacción:

1. **Formularios de Contacto (`/contact`, landings):**
   - **Fuente Única de Verdad (SSOT):** Los contactos se consolidan en la libreta de direcciones de **Roundcube** (`roundcube.contacts` en MySQL) bajo la cuenta institucional (`info@datamaq.com.ar`). Se aplica **deduplicación** por email y teléfono: si el contacto ya existe, se actualiza su vCard 3.0 con el nuevo historial de consulta en lugar de crear registros duplicados.
   - **Backup Inmutable:** Cada envío se almacena íntegro en la base de datos MySQL (`datamaq_leads.leads`) con metadatos completos de auditoría (UTMs, `gclid`, `page_location`, IP, timestamps).
   - **Notificación por Correo Electrónico:** Despacho vía SMTP al buzón de entrada para respaldo directo.
   - **Alerta Instantánea en Telegram:** Notificación en tiempo real con datos de contacto y enlace directo a chat de WhatsApp (`wa.me/...`).

2. **Eventos de Interacción con CTAs (WhatsApp Flotante, Click/Copia de Mail/Teléfono):**
   - **Alerta en Telegram:** Notificación instantánea y concisa con contexto de navegación (página, origen, campaña UTM, elemento y dispositivo).
   - **Buzón Limpio (Sin Spam por Email):** No se despachan correos electrónicos por meros clics o interacciones en botones.
   - **Libreta de Contactos Libre de Basura:** No se crean contactos vacíos ni incompletos en Roundcube.
   - **Auditoría Analítica:** Registro del evento en la base de datos de leads para atribución de conversiones (First-Touch).

---

## 7. Licencia

El **código** de este repositorio (Python, plantillas, CSS, JavaScript, scripts y configuración) se publica bajo la **GNU Affero General Public License v3.0 o posterior** (`AGPL-3.0-or-later`, ver [`LICENSE`](LICENSE)).

**No** están incluidos en esa licencia y quedan con **todos los derechos reservados**:

- Los textos editoriales y comerciales, cursos, lecciones, cuestionarios, guías y casos, estén en [`data/`](data), en las plantillas, en `static/llms*.txt` o en la documentación.
- Las imágenes.
- Los logotipos y la marca DataMaq (ver [`docs/referencia/trademarks.md`](docs/referencia/trademarks.md)).

Los componentes y las marcas de terceros conservan sus propias licencias y titulares.
