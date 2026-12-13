# 3.1 Puesta en marcha práctica con Gemini, Claude y ChatGPT

Una vez que comprendés la arquitectura de **MCP** y el poder de los **Skills locales**, el paso siguiente es configurar tu entorno de trabajo diario para que tus modelos comerciales interactúen fluidamente con tus herramientas locales.

---

## 1. Configuración en Claude Desktop

Anthropic Claude Desktop incluye soporte nativo para servidores MCP basados en el protocolo `stdio`.

La configuración se realiza a través de un archivo JSON ubicado en:
* **Linux:** `~/.config/Claude/claude_desktop_config.json`
* **macOS:** `~/Library/Application Support/Claude/claude_desktop_config.json`
* **Windows:** `%APPDATA%\Claude\claude_desktop_config.json`

Un archivo de configuración básico tiene este formato:

```json
{
  "mcpServers": {
    "filesystem": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-filesystem", "/ruta/a/tu/proyecto"]
    },
    "mi-herramienta-local": {
      "command": "python3",
      "args": ["/ruta/a/servidor_mcp.py"]
    }
  }
}
```

Al reiniciar la aplicación, verás un ícono de herramientas (martillo) en la caja de diálogo que indica que Claude ahora tiene superpoderes para consultar y operar en tu máquina de forma segura.

---

## 2. Configuración con Google Gemini y ChatGPT vía CLI

Para utilizar modelos de Google Gemini o OpenAI ChatGPT con soporte de herramientas locales en entornos de ingeniería y terminal, se emplean herramientas CLI y orquestadores de agentes como **Antigravity CLI (AGY)** o agentes compatibles con el estándar MCP.

La configuración se define típicamente en un archivo de configuración del proyecto (`mcp.json` o settings de la herramienta), donde se especifican los servidores disponibles:

```json
{
  "servers": {
    "optimizador-codigo": {
      "command": "python3",
      "args": ["/home/usuario/.agents/skills/token-optimizer/server.py"]
    }
  }
}
```

---

## 3. Buenas prácticas de seguridad

Al exponer herramientas locales a modelos de lenguaje, seguí siempre estas tres reglas de seguridad:

1. **Principio de menor privilegio:** No otorgues permisos de escritura o ejecución de comandos destructivos a servidores que solo requieren consultar datos.
2. **Confirmación de acciones de alto impacto:** Configurá tu cliente para que solicite confirmación explícita del usuario antes de aplicar cambios en disco o ejecutar comandos con efectos colaterales.
3. **Aislamiento de credenciales:** Nunca hardcodees claves de API o credenciales en los archivos de configuración; utilizá variables de entorno locales protegidas.

---

## Resumen y próximos pasos

Con MCP y Skills locales transformás un simple chat web en un verdadero entorno de pair-programming y automatización de procesos técnicos:
* Cero desperdicio de tokens gracias a podas AST y linters locales en tu propia máquina.
* Integración fluida con bases de datos, repositorios Git y telemetría de planta.
* Seguridad y gobernanza controlada por vos.

Si tu empresa necesita integrar telemetría de planta, automatización de procesos o herramientas de análisis de datos asistidas por inteligencia artificial, en **DataMaq** te ayudamos a diseñar e implementar la arquitectura completa llave en mano.

Ponete en contacto conmigo a través de la página de [contacto](/contact) para evaluar tu proyecto.
