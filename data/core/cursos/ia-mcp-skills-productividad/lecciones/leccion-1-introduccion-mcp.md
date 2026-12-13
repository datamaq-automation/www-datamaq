# 1.1 Model Context Protocol (MCP): Conectando LLMs con el mundo real

Cuando interactuamos con modelos de lenguaje avanzados como **Google Gemini**, **Anthropic Claude** u **OpenAI ChatGPT** a través de sus interfaces de chat web tradicionales, nos encontramos rápidamente con una barrera fundamental: **el modelo está aislado del entorno operativo**. No puede consultar tu base de datos de producción, no puede leer el estado de tus controladores de planta ni tiene acceso directo a los repositorios de tu equipo.

El **Model Context Protocol (MCP)** es un estándar abierto desarrollado para derribar este aislamiento. Permite que cualquier aplicación o agente de IA se conecte de forma segura y bidireccional con fuentes de datos y herramientas externas.

---

## ¿Por qué el chat convencional se queda corto?

En un flujo de trabajo típico de ingeniería o análisis de datos, el usuario termina copiando y pegando fragmentos de código, esquemas de bases de datos o tablas de Excel en la ventana de chat. Este enfoque presenta tres problemas graves:

1. **Desperdicio masivo de tokens:** Cada vez que pegás un archivo completo, consumís miles de tokens que encarecen el costo de la API y saturan la ventana de contexto.
2. **Desactualización inmediata:** La información pegada es una foto estática que no refleja los cambios en tiempo real del sistema.
3. **Imposibilidad de ejecutar acciones:** El modelo te puede sugerir una consulta SQL o un script en Python, pero no puede ejecutarlo por vos ni verificar si funcionó.

---

## La arquitectura Cliente-Servidor de MCP

MCP funciona bajo un modelo simple y robusto de cliente-servidor:

* **Host / Cliente MCP:** La aplicación con la que interactuás (por ejemplo, Claude Desktop, Antigravity CLI o una extensión de VS Code).
* **Protocolo de transporte:** Comunicación liviana mediante entrada/salida estándar (`stdio`) en la misma máquina o mediante HTTP/SSE en red local.
* **Servidores MCP (MCP Servers):** Pequeños programas independientes que exponen tres tipos de primitivas:
  * **Herramientas (Tools):** Funciones ejecutables con argumentos definidos mediante esquemas JSON (por ejemplo: ejecutar una consulta en PostgreSQL, consultar una API REST o buscar un símbolo en el código).
  * **Recursos (Resources):** Datos leíbles estructurados como archivos, logs del sistema o esquemas de base de datos.
  * **Prompts:** Plantillas preconfiguradas para guiar al modelo en tareas especializadas.

---

## Ejemplo ilustrativo

Imaginemos que necesitás auditar el estado de tus mediciones energéticas o revisar un repositorio de software:

* **Sin MCP:** Tenés que abrir tu terminal, correr `git status` o una consulta SQL, copiar el resultado, pegarlo en ChatGPT o Claude y esperar la respuesta.
* **Con MCP:** El modelo invoca directamente la herramienta `search_code` o `query_database` a través del servidor MCP local. El servidor procesa la consulta en milisegundos en tu propia máquina y le devuelve al modelo únicamente el resultado conciso necesario.

---

## Qué podés hacer hoy

1. Identificá qué tareas repetitivas de consulta realizás a diario entre tus herramientas locales y la ventana de chat del navegador.
2. En la siguiente lección veremos cómo los **Skills locales** permiten realizar podas determinísticas de contexto para ejecutar trabajo pesado en tu máquina a costo cero de tokens antes de consultar al modelo.
