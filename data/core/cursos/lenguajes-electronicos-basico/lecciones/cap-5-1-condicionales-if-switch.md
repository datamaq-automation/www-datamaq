### Estructura `if`, `else if`, `else`

Permite tomar decisiones según rangos numéricos o condiciones lógicas (por ejemplo, validar una lectura eléctrica antes de enviarla a la nube):

```cpp
#include <iostream>

int main() {
    float tension_v = 220.4F;

    if (tension_v < 195.0F) {
        std::cout << "Alerta: subtension\n";
    } else if (tension_v > 245.0F) {
        std::cout << "Alerta: sobretension\n";
    } else {
        std::cout << "Tension dentro de rango normal\n";
    }
    return 0;
}
```

### Estructura `switch`

Cuando necesitamos comparar una variable entera o de carácter contra varios valores discretos (comandos o códigos de fase), `switch` resulta más claro que múltiples `else if`:

```cpp
#include <iostream>

int main() {
    char fase = 'R';

    switch (fase) {
        case 'R':
            std::cout << "Fase R: 220.4 V\n";
            break;
        case 'S':
            std::cout << "Fase S: 219.7 V\n";
            break;
        case 'T':
            std::cout << "Fase T: 221.1 V\n";
            break;
        default:
            std::cout << "Fase desconocida\n";
            break;
    }
    return 0;
}
```

> Nunca olvides el `break;` al final de cada `case`, salvo que quieras intencionalmente que la ejecución continúe hacia el caso siguiente (*fall-through*).

### Micro-desafío práctico

> Escribí un menú en consola con `switch` que reciba un código entero (`1`: Saludo, `2`: Lectura instantánea, `3`: Energía acumulada) y muestre qué operación se pidió, con un mensaje de error para cualquier otro código.

### Resumen

- `if / else if / else` evalúa rangos y expresiones booleanas complejas.
- `switch` selecciona entre valores discretos (`int`, `char` o `enum`) con `case`, `break` y `default`.
