### Biblioteca matemática `<cmath>`

Para cálculos eléctricos (potencia aparente a partir de activa y reactiva, valor absoluto, raíces o potencias) C++ ofrece `<cmath>`:

- `std::fabs(x)`: valor absoluto en punto flotante.
- `std::sqrt(x)`: raíz cuadrada (útil para $S = \sqrt{P^2 + Q^2}$).
- `std::pow(base, exp)`: potencia.

```cpp
#include <cmath>
#include <iostream>

int main() {
    float p_watt = 1105.8F;
    float q_var = 224.2F;
    float s_va = std::sqrt((p_watt * p_watt) + (q_var * q_var));
    std::cout << "Potencia aparente calculada: " << s_va << " VA\n";
    return 0;
}
```

### Caracteres con `<cctype>`

`<cctype>` permite validar o normalizar caracteres individuales recibidos por consola o puerto serie:

- `std::isdigit(c)`: verifica si es dígito `'0'..'9'`.
- `std::isalpha(c)`: verifica si es letra.
- `std::toupper(c)`: convierte a mayúscula (por ejemplo `'r'` -> `'R'`).

### Cadenas estilo C (`<cstring>` y `std::snprintf`)

En sistemas embebidos como el ESP32 conviene evitar la clase `String` dinámica para no fragmentar la memoria RAM. En su lugar se usan arreglos de caracteres (`char[]`) de tamaño fijo junto con `<cstring>` y `<cstdio>`:

- `std::strlen(texto)`: longitud de la cadena hasta el terminador nulo `'\0'`.
- `std::strcmp(a, b)`: devuelve `0` si ambas cadenas son iguales.
- `std::snprintf(buf, tam, formato, ...)`: formatea texto y números de forma segura sin desbordar el búfer.

```cpp
#include <cstdio>
#include <cstring>
#include <iostream>

int main() {
    char payload[64];
    float v_rms = 220.4F;
    std::snprintf(payload, sizeof(payload), "{\"tension_v\":%.1f}", v_rms);
    std::cout << payload << " (bytes: " << std::strlen(payload) << ")\n";
    return 0;
}
```

### Micro-desafío práctico

> Pedí al usuario una letra de fase (`r`, `s` o `t`), normalizala a mayúscula con `std::toupper` y formateá con `std::snprintf` un texto como `"Fase R: 220.4 V"` dentro de un arreglo `char mensaje[48]`.

### Resumen

- `<cmath>` aporta funciones matemáticas (`std::sqrt`, `std::fabs`, `std::pow`).
- `<cctype>` inspecciona y transforma caracteres (`std::isdigit`, `std::toupper`).
- `<cstring>` y `std::snprintf` permiten manipular cadenas de tamaño fijo sin usar memoria dinámica (`heap`), una práctica habitual en firmware.
