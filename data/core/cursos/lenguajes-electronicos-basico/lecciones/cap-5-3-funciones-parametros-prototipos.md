### ¿Por qué dividir el código en funciones?

Una función encapsula una tarea concreta con entradas (**parámetros**) y una salida (**valor de retorno**). Esto evita repetir código y permite probar cada regla por separado.

```cpp
#include <iostream>

// Prototipo (declaración)
float calcular_potencia_aparente(float tension_v, float corriente_a);

int main() {
    float s_r = calcular_potencia_aparente(220.4F, 5.12F);
    std::cout << "Fase R: " << s_r << " VA\n";
    return 0;
}

// Implementación (definición)
float calcular_potencia_aparente(float tension_v, float corriente_a) {
    return tension_v * corriente_a;
}
```

### Funciones puras y paso por valor

- **Paso por valor:** la función recibe una copia de la variable (`float tension_v`). Modificarla adentro no altera la variable original de `main()`.
- **Función pura:** su resultado depende únicamente de sus argumentos y no modifica variables globales ni imprime en pantalla. Por eso es tan fácil testearla en la PC.

> Si una función no devuelve ningún valor, su tipo de retorno es `void` (por ejemplo, una función que solo muestra un reporte en consola).

### Micro-desafío práctico

> Escribí dos funciones puras: `bool supera_corriente_maxima(float corriente_a, float limite_a)` y `float potencia_activa_estimada(float v, float i, float pf)` y probalas desde `main()`.

### Resumen

- El **prototipo** informa al compilador la firma de la función (suele ir en el `.hpp`); la **implementación** contiene el código (suele ir en el `.cpp`).
- Las funciones puras no tienen efectos secundarios y son la base de las pruebas unitarias.
