# 1.1 Arquitectura de OpenCode: Modos Plan y Build en la terminal

**OpenCode** es un agente de desarrollo de código autónomo diseñado específicamente para ejecutarse en la terminal. A diferencia de las interfaces gráficas o extensiones pesadas de IDE, OpenCode opera directamente sobre la línea de comandos con una interfaz basada en texto (TUI), integrándose de forma natural con las herramientas nativas de Linux y Git.

---

## La Separación Sagrada: Modo Plan vs Modo Build

Uno de los errores más comunes al trabajar con agentes de IA es permitir que el modelo comience a editar archivos o escribir código sin haber analizado el problema a fondo. Esto genera ediciones desordenadas, regresiones y pérdida de tiempo.

OpenCode resuelve este problema mediante dos modos de operación claramente diferenciados:

### 1. Modo Plan (Diseño y Análisis de Solo Lectura)
* **Objetivo:** Explorar el repositorio, entender la arquitectura existente, leer contratos de tipos y definir una estrategia paso a paso.
* **Restricción estricta:** En este modo, el agente **no tiene herramientas de escritura ni ejecución destructiva**. Solo puede leer archivos, buscar referencias y generar planes en Markdown.
* **Resultado:** Un plan de trabajo claro con criterios de aceptación, pruebas a escribir y dependencias mapeadas, listo para ser revisado por el desarrollador.

### 2. Modo Build (Ejecución Quirúrgica y TDD)
* **Objetivo:** Implementar los cambios especificados en el plan siguiendo Desarrollo Guiado por Pruebas (TDD).
* **Herramientas activas:** Herramientas de edición quirúrgica (`replace_file_content`), ejecución de comandos de consola locales y validación de suites de pruebas.
* **Regla de oro:** Cada cambio se verifica localmente con pruebas unitarias antes de avanzar al siguiente paso del plan.

---

## Navegación y Atajos Esenciales en la TUI

La interfaz de terminal de OpenCode está pensada para la velocidad:

* **Conmutación de Modo:** Podés alternar rápidamente entre modos usando `/plan` y `/build`.
* **Auto-completado con Tab:** Presioná `Tab` para auto-completar rutas de archivos y nombres de comandos disponibles.
* **Inyección de Archivos (`@`):** Escribí `@nombre_archivo` para inyectar un archivo específico en el contexto sin tener que escribir su ruta completa.
* **Historial y Cancelación:** `Ctrl + C` cancela una herramienta en ejecución sin abortar la sesión; `Ctrl + D` o `/exit` finaliza limpiamente.

---

## Ejemplo ilustrativo de flujo de trabajo

Supongamos que necesitás agregar un nuevo validador de datos en tu aplicación:

1. **Iniciás en Modo Plan:** Le pedís al agente: *"Analizá cómo se validan los esquemas actuales en src/ y diseñá un validador para números de medidor de 12 dígitos"*.
2. **Revisión del plan:** El agente inspecciona el código sin modificar nada y te presenta un plan detallado con el archivo a crear y los casos de test a cubrir.
3. **Paso a Modo Build:** Aprobás el plan con `/build`. El agente escribe primero el test en `tests/`, corre `pytest` (falla en rojo), implementa la lógica mínima (pasa en verde) y corre el formateador local.

---

## Qué podés hacer hoy

1. Probá abrir OpenCode en uno de tus proyectos y ejecutá una tarea de investigación en Modo Plan para comprobar cómo mapea la arquitectura sin tocar archivos.
2. En la siguiente lección profundizaremos en cómo gobernar el comportamiento del agente mediante directivas maestras en `AGENTS.md`.
