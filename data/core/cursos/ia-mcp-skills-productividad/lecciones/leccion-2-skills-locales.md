# 2.1 Skills locales: ejecución determinística y optimización de contexto

Un **Skill** es un paquete modular de instrucciones, scripts ejecutables y recursos diseñado para dotar a un agente de IA de una competencia técnica concreta.

Mientras que un prompt genérico le dice al modelo *"hacé tu mejor esfuerzo para resolver esto"*, un Skill le brinda al modelo el algoritmo exacto, las herramientas locales y las reglas de negocio necesarias para operar con máxima precisión y mínimo consumo de recursos.

---

## El Principio de Oro: Trabajo pesado en hardware local (Cero Costo de Tokens)

La mayoría de las interacciones con LLMs sufren de sobredosis de contexto: se envían archivos completos de miles de líneas solo para que el modelo edite una función de cinco renglones.

El hardware de tu propia computadora (procesador multi-núcleo, memoria RAM y disco SSD rápido) puede absorber el 100% del procesamiento estructural previo y posterior:

1. **Poda de Árbol Sintáctico (AST):** En lugar de enviar un archivo de código completo de 800 líneas a la API remota, un script local extrae únicamente las firmas de las clases, métodos y anotaciones de tipo (skeletonization). El modelo recibe un resumen de menos de 400 tokens con todo lo que necesita saber para interactuar con el módulo.
2. **Formateo y Linters locales:** Ejecutar formateadores y linters rápidos en tu CPU local antes y después de cada edición. Si hay un error de sintaxis o estilo, se repara automáticamente en local sin consultar a la API.
3. **Validación determinística:** Ejecutar pruebas automáticas en local de forma inmediata. Si un test falla, se envía únicamente el traceback puntual en lugar de toda la salida de la consola.

---

## Estructura de un Skill profesional

Un Skill bien diseñado sigue una estructura de archivos limpia y predecible:

```
mi-skill/
├── SKILL.md       # Instrucciones maestras, directivas y cuándo invocarlo
├── scripts/       # Scripts ejecutables en Python, Bash o Node (trabajo pesado)
└── references/    # Documentación técnica de referencia o esquemas
```

En el archivo `SKILL.md`, se define claramente el propósito del skill mediante metadatos frontmatter y se le indica al modelo en qué situaciones debe apoyarse en los scripts locales para no improvisar soluciones desde cero.

---

## Ejemplo ilustrativo

Supongamos que necesitás auditar un archivo grande de configuración o un módulo de análisis:

* **Enfoque tradicional:** Enviar el archivo entero de 15.000 tokens a Gemini o Claude. Costo alto, latencia perceptible y riesgo de que el modelo pierda el foco por saturación de contexto.
* **Enfoque con Skill local:** Ejecutar un script local (`prune_ast.py` o `prune_schema.py`) que resume la interfaz en 300 tokens. El modelo analiza el resumen y devuelve un diff quirúrgico de 10 líneas que se aplica automáticamente en local.

El resultado es un ahorro del 70% al 90% en tokens de entrada y salida, con respuestas casi instantáneas y sin errores de contexto.

---

## Qué podés hacer hoy

1. Revisá los scripts que utilizás frecuentemente en tu equipo y evaluá cuáles podrían empaquetarse como herramientas reutilizables.
2. En la próxima lección veremos cómo conectar estos componentes a clientes como Claude Desktop, Antigravity CLI y plataformas con soporte MCP.
