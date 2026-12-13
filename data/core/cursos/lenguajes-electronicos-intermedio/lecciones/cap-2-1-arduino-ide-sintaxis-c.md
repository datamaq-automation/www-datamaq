### Puesta en Marcha con Arduino IDE y Estructura en C/C++

El entorno de desarrollo oficial para programar la placa **Arduino Uno** es el **Arduino IDE** (o VS Code con PlatformIO). El lenguaje de programación utilizado es **C/C++** adaptado a la arquitectura de microcontroladores.

#### Estructura Principal de un Sketch en C/C++

A diferencia de un programa tradicional en C donde la ejecución comienza en `main()`, la abstracción de Arduino nos proporciona dos funciones principales obligatorias:

```cpp
// 1. Configuración inicial (se ejecuta una sola vez al encender o reiniciar la placa)
void setup() {
  // Inicialización de pines, comunicación serie y librerías
}

// 2. Bucle principal (se ejecuta repetidamente de forma infinita)
void loop() {
  // Código de control que se repite continuamente
}
```

---

### Tipos de Datos Estáticos en C/C++

A diferencia de lenguajes de tipado dinámico como Python, en C/C++ es obligatorio **declarar explícitamente el tipo de dato** de cada variable antes de usarla:

```cpp
int contador = 0;              // Entero de 16 bits (-32,768 a 32,767)
float voltaje = 4.85;           // Número decimal en coma flotante (32 bits)
bool estadoBoton = false;       // Valor booleano (true / false)
const int PIN_SENSOR = A0;      // Constante de solo lectura (no se puede modificar)
```

---

### Micro-desafío Práctico

> Creá una variable `temperaturaUmbral` de tipo `float` igual a `37.5` y una variable booleana `alertaActiva` en `false`. Escribí dentro de `setup()` una condición `if` que cambie `alertaActiva` a `true` si la temperatura supera el umbral.
