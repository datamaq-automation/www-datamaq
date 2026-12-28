### Variables locales y globales

El **ámbito (scope)** determina dónde existe una variable:

- **Variable local:** declarada dentro de una función o bloque `{}`. Solo existe mientras se ejecuta ese bloque. Es la opción recomendada.
- **Variable global:** declarada fuera de todas las funciones. Cualquier función del archivo puede leerla o modificarla, lo que vuelve más difícil rastrear errores en sistemas grandes.

```cpp
#include <iostream>

constexpr float kLimiteCorrienteA = 32.0F;  // Constante global segura

int main() {
    float corriente_r = 5.12F;              // Variable local a main()
    std::cout << "Corriente fase R: " << corriente_r << " A\n";
    return 0;
}
```

### Operadores aritméticos, relacionales y lógicos

| Categoría | Operadores | Ejemplo en metrología |
| :--- | :--- | :--- |
| Aritméticos | `+`, `-`, `*`, `/`, `%` | `s = v * i;` (potencia aparente) |
| Relacionales | `==`, `!=`, `<`, `<=`, `>`, `>=` | `freq >= 45.0F` |
| Lógicos | `&&` (AND), `\|\|` (OR), `!` (NOT) | `freq >= 45.0F && freq <= 65.0F` |
| Ternario | `cond ? valor_si : valor_no` | `(pf >= 0.90F) ? "OK" : "Bajo"` |

> Cuidado con la división entera: en C++, `5 / 2` da `2` (entero). Si necesitás decimales, al menos un operando debe ser flotante (`5.0F / 2.0F` da `2.5F`).

### Ejemplo con operador ternario (`?:`)

```cpp
#include <iostream>

int main() {
    float factor_potencia = 0.98F;
    const char* estado = (factor_potencia >= 0.90F) ? "Optimo" : "Revisar";
    std::cout << "Factor de potencia: " << estado << "\n";
    return 0;
}
```

### Micro-desafío práctico

> Calculá la potencia aparente `S = V * I` para tres fases (`R`, `S`, `T`), sumá la potencia aparente total y usá el operador ternario `?:` para imprimir si la carga total supera los `3500.0F` VA.

### Resumen

- Preferí variables locales y constantes globales (`constexpr`) frente a variables globales mutables.
- En C++, `&&`, `||` y `!` combinan condiciones booleanas.
- El operador ternario `?:` permite elegir entre dos valores en una sola expresión.
