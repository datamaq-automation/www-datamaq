### Estructura de un programa en C++17

Todo programa ejecutable en C++ comienza su ejecución en una función llamada **`main`**. A diferencia de los lenguajes interpretados, un archivo `.cpp` no se ejecuta directamente: primero pasa por el **compilador** y luego por el **linkeador**.

```cpp
#include <iostream>

int main() {
    std::cout << "Monitor trifasico: sistema iniciado\n";
    return 0;
}
```

Partes esenciales:

- `#include <iostream>`: incorpora la biblioteca estándar de entrada y salida por consola.
- `int main()`: punto de entrada del programa; devuelve un entero (`0` indica que finalizó sin errores).
- `{ ... }`: las **llaves** delimitan el bloque de instrucciones de la función.
- `;`: cada sentencia simple termina en **punto y coma**.

### Del código fuente al ejecutable: compilar y linkear

Cuando ejecutás `g++ -std=c++17 -Wall -Wextra programa.cpp -o programa` en la terminal:

1. **Preprocesador:** resuelve las directivas que empiezan con `#` (como `#include`).
2. **Compilador:** verifica la sintaxis/tipos y traduce cada `.cpp` a código objeto (`.o`).
3. **Linkeador (enlazador):** une los archivos `.o` y las bibliotecas estándar para producir el binario ejecutable (`programa`).

> Si hay un error de sintaxis o de tipo, el compilador detiene el proceso antes de generar el ejecutable. Esto detecta fallos en la PC antes de grabar código en un microcontrolador.

### Entrada y salida básica por consola

Con `std::cout` mostramos mensajes y mediciones; con `std::cin` leemos datos ingresados por teclado:

```cpp
#include <iostream>

int main() {
    float tension_v = 0.0F;
    std::cout << "Ingrese la tension medida (V): ";
    std::cin >> tension_v;
    std::cout << "Tension registrada: " << tension_v << " V\n";
    return 0;
}
```

### Micro-desafío práctico

> Escribí un programa en C++17 que pida por teclado el nombre de una fase (`R`, `S` o `T`) y un valor de corriente en Amperios, los muestre en pantalla y compilalo con `g++ -std=c++17 -Wall -Wextra`.

### Resumen

- Un programa C++ inicia en `int main()` y usa llaves `{}` y punto y coma `;`.
- Compilar traduce a código objeto; linkear une módulos y bibliotecas en el ejecutable.
- `std::cout` y `std::cin` permiten entrada/salida básica sin necesidad de hardware externo.
