### Espacios de nombres (`namespace`) en C++17

En proyectos con varios subsistemas (`metrologia`, `telemetria`, `conexion`, `placa`), los `namespace` organizan símbolos por módulo y capa evitando colisiones de nombres. Desde C++17 se pueden anidar en una sola línea:

```cpp
namespace metrologia::domain {
    [[nodiscard]] bool es_frecuencia_valida(float freq_hz);
    [[nodiscard]] bool es_factor_potencia_valido(float pf);
}  // namespace metrologia::domain
```

### Separación `.hpp` / `.cpp` e `include` absolutos

El proyecto del curso organiza el código por módulos dentro de `src/`:

- **Encabezado (`.hpp`):** contiene `#pragma once`, tipos (`struct`), constantes y prototipos. Se incluye con ruta absoluta desde `src/`, por ejemplo: `#include "metrologia/domain/mediciones.hpp"`.
- **Implementación (`.cpp`):** incluye su propio `.hpp` en la primera línea de código y define el cuerpo de las funciones.

### El atributo `[[nodiscard]]`

Colocar `[[nodiscard]]` delante de una función que devuelve `bool` o un resultado crítico le pide al compilador emitir una advertencia si quien la llama ignora el valor devuelto. En sistemas embebidos evita pasar por alto lecturas fallidas o validaciones.

### Micro-desafío práctico

> Separá `MetricasFase` y una función `[[nodiscard]] bool es_tension_nominal(float v_rms)` en `mediciones.hpp` y `mediciones.cpp`, y compilalos junto a un `main.cpp` que omita el retorno a propósito para observar la advertencia del compilador.

### Resumen

- `namespace modulo::capa` expresa la arquitectura directamente en el código.
- Los `.hpp` declaran contratos; los `.cpp` implementan la lógica.
- `[[nodiscard]]` convierte el descuido de valores de retorno en una alerta temprana de compilación.
