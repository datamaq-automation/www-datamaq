### Tipos de datos fundamentales en C++

C++ es un lenguaje de **tipado estático**: toda variable declara explícitamente qué tipo de dato almacena y cuánta memoria ocupa.

| Tipo | Uso habitual | Ejemplo eléctrico |
| :--- | :--- | :--- |
| `int` | Enteros con signo | `int intentos = 0;` |
| `float` | Decimales de precisión simple (sufijo `F`) | `float tension = 220.4F;` |
| `double` | Decimales de doble precisión | `double energia_kwh = 1450.235;` |
| `bool` | Valores lógicos (`true` / `false`) | `bool conectado = true;` |
| `char` | Un carácter ASCII | `char fase = 'R';` |

### Modificadores de tipo y `<cstdint>`

En sistemas embebidos el tamaño exacto de cada entero importa (tramas binarias, registros de hardware, contadores):

- `unsigned`: solo valores positivos o cero (duplica el rango positivo).
- `<cstdint>`: define enteros de ancho fijo independientes de la arquitectura:
  - `std::uint8_t`: 8 bits sin signo (`0` a `255`), usado en bytes de protocolo (por ejemplo `0x7E`).
  - `std::uint16_t`: 16 bits sin signo (`0` a `65535`), usado en números de secuencia y registros.
  - `std::uint32_t`: 32 bits sin signo, usado en contadores y tiempos en `millis()`.

### Constantes: `const` y `constexpr`

- `const`: el valor no puede modificarse después de inicializarse.
- `constexpr`: constante evaluada en tiempo de compilación (cero costo de RAM en el microcontrolador).

```cpp
#include <cstdint>
#include <iostream>

constexpr float kTensionNominalV = 220.0F;
constexpr std::uint8_t kInicioTrama = 0x7E;

int main() {
    const std::uint32_t secuencia = 1;
    double energia_kwh = 1450.235;
    std::cout << "Seq: " << secuencia << " | Energia: " << energia_kwh << " kWh\n";
    return 0;
}
```

### Micro-desafío práctico

> Declará constantes `constexpr` para la frecuencia mínima (`45.0F` Hz) y máxima (`65.0F` Hz) de red, y variables de tipo `std::uint32_t` y `double` para simular un contador de secuencia y energía acumulada.

### Resumen

- En C++ cada variable tiene tipo explícito; usar `float` con `F` (`50.02F`) evita conversiones innecesarias.
- `<cstdint>` garantiza tamaños exactos (`uint8_t`, `uint16_t`, `uint32_t`) portables entre PC y ESP32.
- `constexpr` fija constantes en compilación sin desperdiciar memoria.
