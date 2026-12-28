### Reglas del dominio eléctrico como funciones puras

En un medidor trifásico conectado, antes de enviar una medición a la nube, el firmware valida que los valores eléctricos estén dentro de rangos físicos coherentes. En el proyecto del curso, esas reglas viven en el módulo `metrologia/domain/`, escritas en C++17 puro, sin depender de Arduino ni del ESP32.

Este es el contenido de `mediciones.cpp`:

```cpp
#include "mediciones.hpp"

namespace metrologia::domain {

bool es_frecuencia_valida(float freq_hz) {
    return freq_hz >= 45.0F && freq_hz <= 65.0F;
}

bool es_factor_potencia_valido(float pf) {
    return pf >= -1.0F && pf <= 1.0F;
}

}  // namespace metrologia::domain
```

Y sus declaraciones en `mediciones.hpp`:

```cpp
#pragma once

namespace metrologia::domain {

[[nodiscard]] bool es_frecuencia_valida(float freq_hz);
[[nodiscard]] bool es_factor_potencia_valido(float pf);

}  // namespace metrologia::domain
```

> El rango de 45 a 65 Hz es una decisión de diseño: abarca redes de 50 Hz (como la argentina) y de 60 Hz con margen, y descarta lecturas corruptas. No es el límite de calidad que exige una distribuidora, que es mucho más estrecho.

### ¿Qué conceptos nuevos aparecen acá?

- `namespace metrologia::domain`: agrupa las funciones dentro de un espacio de nombres para evitar colisiones con otros módulos (`telemetria`, `conexion`).
- `[[nodiscard]]`: atributo de C++17 que le pide al compilador advertir si alguien llama a la función e ignora el `bool` que devuelve.
- **Independencia de hardware:** como no usa `Serial` ni `WiFi`, podés compilarlo y probarlo directamente en tu PC.

### Cómo probarlo hoy mismo en tu PC

```cpp
#include <iostream>

namespace metrologia::domain {
bool es_frecuencia_valida(float freq_hz) {
    return freq_hz >= 45.0F && freq_hz <= 65.0F;
}
}  // namespace metrologia::domain

int main() {
    std::cout << "50.02 Hz valida? "
              << metrologia::domain::es_frecuencia_valida(50.02F) << "\n";
    std::cout << "0.0 Hz valida? "
              << metrologia::domain::es_frecuencia_valida(0.0F) << "\n";
    return 0;
}
```

### Micro-desafío práctico

> Agregá al ejemplo una función `bool es_sobrecorriente(float current_rms)` que devuelva `true` si la corriente supera `32.0F` Amperios y probala con los valores `5.12F` y `35.0F`.

### Resumen

- Las reglas críticas de un sistema embebido pueden escribirse como funciones puras en C++17.
- `es_frecuencia_valida` (45 a 65 Hz) y `es_factor_potencia_valido` (-1 a 1) evitan publicar lecturas corruptas.
- En el Nivel Intermedio vas a ver cómo estas funciones se combinan con `struct`, interfaces y pruebas automatizadas con GoogleTest.
