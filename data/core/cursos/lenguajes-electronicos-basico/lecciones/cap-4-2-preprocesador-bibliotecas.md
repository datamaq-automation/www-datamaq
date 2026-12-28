### Instrucciones al preprocesador

Antes de compilar, el **preprocesador** procesa todas las líneas que comienzan con `#`:

| Directiva | Para qué sirve | Ejemplo |
| :--- | :--- | :--- |
| `#include <...>` | Incluye un encabezado de la biblioteca estándar o del sistema | `#include <cstdint>` |
| `#include "..."` | Incluye un encabezado propio del proyecto | `#include "mediciones.hpp"` |
| `#pragma once` | Evita que un archivo `.hpp` se incluya dos veces en la misma compilación | Primera línea de cada `.hpp` |
| `#ifdef` / `#endif` | Compilación condicional (por ejemplo, modo simulado vs placa real) | `#ifdef USE_MOCK_METROLOGY` |

### Biblioteca estándar vs biblioteca de usuario

- **Biblioteca estándar:** viene con el compilador C++ (`<iostream>`, `<cmath>`, `<cstdint>`, `<cstring>`, `<cctype>`). Siempre está disponible en PC y en ESP32.
- **Biblioteca o módulo de usuario:** encabezados `.hpp` e implementaciones `.cpp` escritos por nosotros para organizar el problema (por ejemplo, `mediciones.hpp` y `mediciones.cpp` en el módulo `metrologia` de nuestro medidor de ejemplo).

```cpp
// mediciones.hpp (encabezado de usuario)
#pragma once

bool es_frecuencia_valida(float freq_hz);
```

```cpp
// main.cpp
#include "mediciones.hpp"
#include <iostream>

int main() {
    std::cout << es_frecuencia_valida(50.02F) << "\n";
    return 0;
}
```

> Separar la declaración (`.hpp`) de la implementación (`.cpp`) permite compilar módulos por separado y reutilizar el mismo código de dominio tanto en pruebas de PC como en el firmware del ESP32.

### Micro-desafío práctico

> Creá un encabezado `reglas.hpp` con `#pragma once` que declare una función `float potencia_aparente(float v, float i);`, implementala en `reglas.cpp` y usala desde `main.cpp` compilando ambos `.cpp` juntos con `g++`.

### Resumen

- El preprocesador resuelve `#include`, `#pragma once` y `#ifdef` antes de compilar.
- `#include <...>` busca en el sistema; `#include "..."` busca archivos del proyecto.
- `#pragma once` protege los encabezados contra inclusiones múltiples.
