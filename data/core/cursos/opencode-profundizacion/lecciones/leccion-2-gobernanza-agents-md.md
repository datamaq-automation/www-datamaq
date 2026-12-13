# 2.1 Directivas de proyecto y AGENTS.md: gobernanza sin alucinaciones

Los modelos de lenguaje más potentes pueden generar código brillante o cometer errores catastróficos según la claridad y rigor de las instrucciones que reciben.

El archivo `AGENTS.md` (o archivo de directivas del repositorio) es el contrato maestro que define la arquitectura, las restricciones técnicas y las reglas operativas que el agente debe respetar sin excepción.

---

## ¿Por qué los agentes fallan sin directivas explícitas?

Cuando un agente no tiene un marco de referencia estricto en el repositorio, tiende a:
* **Inventar convenciones:** Mezclar estilos de código, introducir librerías redundantes o alterar la arquitectura existente.
* **Romper capas de software:** Escribir consultas a bases de datos directamente dentro de controladores web o plantillas visuales.
* **Hacer cambios masivos incontrolables:** Reescribir archivos completos de cientos de líneas en lugar de aplicar ediciones quirúrgicas.
* **Alucinar datos de negocio:** Asumir precios, endpoints o credenciales sin consultar la fuente de verdad.

---

## Anatomía de un archivo AGENTS.md efectivo

Un `AGENTS.md` robusto debe responder con total claridad a cuatro dimensiones:

### 1. Arquitectura y Restricciones de Dominio
Define las capas del sistema y qué tiene permitido cada una. Por ejemplo:
* Capa de Dominio: Estrictamente Python puro (`dataclass`), sin frameworks externos.
* Capa de Aplicación: Casos de uso y validación de esquemas (Pydantic / DTOs).
* Capa de Infraestructura: Endpoints FastAPI y adaptadores de bases de datos.

### 2. Calidad y Verificación Local Obligatoria
Indica al agente qué comandos debe ejecutar en la máquina local antes de considerar terminada una tarea:
* Pruebas unitarias: `pytest`
* Formateo y linters: `ruff check --fix`
* Chequeo estricto de tipos: `pyright`

### 3. Reglas de Git y Commits Atómicos
Establece la política de control de versiones:
* Prohibido realizar un único commit paraguas al final de la sesión.
* Cada fase o funcionalidad debe confirmarse atómicamente con mensajes descriptivos bajo Conventional Commits (`feat(...)`, `fix(...)`, `docs(...)`).

### 4. Seguridad y Producción
Define las líneas rojas:
* Prohibición terminante de ejecutar scripts destructivos en servidores de producción.
* El despliegue se realiza exclusivamente a través de flujos autorizados de CI/CD.

---

## Ejemplo ilustrativo

Si un desarrollador le pide al agente: *"Agregá un endpoint para consultar el estado del medidor"*, un agente sin `AGENTS.md` podría escribir una función de 40 líneas con SQL embebido en el router.

Con un `AGENTS.md` bien configurado, el agente:
1. Crea la entidad en Dominio.
2. Define el caso de uso y DTO en Aplicación.
3. Conecta el endpoint delgado en Infraestructura delegando en el servicio.
4. Escribe el test unitario correspondiente y verifica con `pytest` y `pyright` antes de reportar el resultado.

---

## Qué podés hacer hoy

1. Revisá si tus proyectos cuentan con un archivo `AGENTS.md` o directivas claras de arquitectura.
2. En la última lección aprenderemos a ejecutar OpenCode en modo desatendido (headless) dentro de scripts y pipelines de integración continua.
