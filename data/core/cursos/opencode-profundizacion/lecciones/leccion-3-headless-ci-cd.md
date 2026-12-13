# 3.1 Modo Headless, scripts y automatización de CI/CD

Hasta ahora vimos cómo operar **OpenCode** de manera interactiva en la terminal a través de su interfaz TUI. Sin embargo, uno de los mayores potenciales de los agentes modernos radica en su capacidad de ejecutarse en **modo desatendido (headless)** dentro de scripts de automatización y pipelines de integración continua (CI/CD).

---

## ¿Qué es el modo Headless?

El modo headless permite invocar a OpenCode pasándole una instrucción o tarea directamente como parámetro desde la línea de comandos, sin abrir la interfaz interactiva.

El agente se inicia, carga el contexto del proyecto y las reglas de `AGENTS.md`, ejecuta las herramientas necesarias para resolver el objetivo, valida el resultado y finaliza devolviendo un código de salida estándar (0 si tuvo éxito, distinto de 0 si falló).

```bash
# Ejemplo de invocación en modo headless
opencode run "Ejecutar la suite de tests, aislar cualquier falla y aplicar las correcciones mínimas requeridas"
```

---

## Casos de uso prácticos en flujos de desarrollo

El modo headless es ideal para automatizar tareas repetitivas de mantenimiento que consumen tiempo valioso del equipo:

1. **Auto-reparación de linters y formato:** Automatizar la corrección de inconsistencias de estilo o imports no utilizados antes de abrir un Pull Request.
2. **Actualización de dependencias y migraciones:** Ejecutar tareas rutinarias de actualización de librerías verificando que ninguna prueba se rompa.
3. **Generación automática de documentación:** Mantener actualizados diagramas, resúmenes de endpoints o catálogos a partir del código fuente.
4. **Revisión de Pull Requests:** Analizar cambios propuestos en GitHub Actions y comentar sugerencias o advertencias de seguridad antes del merge.

---

## Integración con GitHub Actions

Podés integrar agentes headless en tus flujos de CI/CD mediante un archivo de workflow estándar en `.github/workflows/`:

```yaml
name: Tareas Automáticas de Calidad

on:
  pull_request:
    branches: [main]

jobs:
  verificacion-asistida:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Configurar entorno Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.12'
      - name: Ejecutar verificación automática
        run: |
          pip install -r requirements.txt
          pytest -q
```

---

## Buenas prácticas para pipelines autónomos

* **Límites de iteración estrictos:** Definí siempre un número máximo de pasos para evitar que el agente entre en bucles infinitos en caso de bloqueos imprevistos.
* **Control de presupuestos de tokens:** Monitoreá el consumo de tokens en tareas desatendidas y apoyate en podas de contexto y herramientas locales para mantener el costo bajo control.
* **Revisión humana final:** Toda automatización debe culminar en un Pull Request que sea finalmente aprobado por un desarrollador humano antes de publicarse en producción.

---

## Resumen y próximos pasos

Al dominar OpenCode en sus modos interactivo y headless:
* Organizás tu trabajo técnico separando rigurosamente el diseño de la implementación.
* Establecés gobernanza y arquitectura limpia mediante directivas inviolables en `AGENTS.md`.
* Automatizás el trabajo pesado y la integración continua con máxima confiabilidad.

En **DataMaq** aplicamos estos mismos principios de ingeniería rigurosa, automatización y telemetría tanto en desarrollo de software como en monitoreo industrial y gestión energética en planta.

Si querés capacitar a tu equipo o implementar soluciones de telemetría y automatización técnica en tu empresa, contactanos a través de nuestra página de [contacto](/contact).
