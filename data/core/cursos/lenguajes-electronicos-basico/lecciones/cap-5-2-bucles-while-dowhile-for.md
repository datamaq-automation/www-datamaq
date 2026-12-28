### ¿Cuándo usar cada bucle en C++?

| Bucle | Cuándo evalúa la condición | Uso típico |
| :--- | :--- | :--- |
| `while` | Al **inicio** (puede ejecutarse 0 veces) | Esperar mientras una condición se mantenga |
| `do ... while` | Al **final** (se ejecuta al menos 1 vez) | Validar entrada del usuario o reintentar al menos una vez |
| `for` | Al **inicio**, con inicialización y paso en una línea | Recorrer arreglos o repetir $N$ muestras conocidas |

### `while` y `do ... while`

```cpp
#include <iostream>

int main() {
    int intento = 1;
    while (intento <= 3) {
        std::cout << "Intento de lectura #" << intento << "\n";
        intento++;
    }

    float freq = 0.0F;
    do {
        std::cout << "Ingrese frecuencia valida (45 a 65 Hz): ";
        std::cin >> freq;
    } while (freq < 45.0F || freq > 65.0F);

    std::cout << "Frecuencia aceptada: " << freq << " Hz\n";
    return 0;
}
```

### Bucle `for` sobre muestras eléctricas

```cpp
#include <iostream>

int main() {
    constexpr int kFases = 3;
    float corrientes[kFases] = {5.12F, 4.95F, 5.08F};
    float suma = 0.0F;

    for (int i = 0; i < kFases; i++) {
        suma += corrientes[i];
    }

    std::cout << "Corriente promedio: " << (suma / kFases) << " A\n";
    return 0;
}
```

### Micro-desafío práctico

> Usá un bucle `for` para sumar los 8 bytes de una trama corta y un bucle `do ... while` para pedir un número de muestras positivo (`n > 0`).

### Resumen

- `while` repite mientras se cumpla la condición; `do ... while` garantiza al menos una ejecución.
- `for (inicio; condicion; paso)` es ideal para iterar un número conocido de veces o recorrer arreglos.
