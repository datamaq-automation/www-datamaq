### Salidas Digitales en C/C++ (`pinMode` y `digitalWrite`)

Los pines de entrada/salida de propósito general (**GPIO**) de la placa Arduino Uno se pueden configurar individualmente para comportarse como salidas de voltaje ($0\text{ V}$ o $5\text{ V}$).

#### Configuración y Escritura Digital

Para manejar una salida digital utilizamos dos funciones nativas del núcleo de Arduino:

* `pinMode(pin, OUTPUT)`: Configura el pin indicado como salida.
* `digitalWrite(pin, estado)`: Establece el nivel lógico del pin en `HIGH` ($5\text{ V}$) o `LOW` ($0\text{ V}$).

```cpp
const int PIN_LED = 13; // El pin 13 tiene un LED incorporado en la placa

void setup() {
  pinMode(PIN_LED, OUTPUT); // Configura el pin 13 como salida
}

void loop() {
  digitalWrite(PIN_LED, HIGH); // Enciende el LED (5V)
  delay(1000);                 // Espera 1000 milisegundos (1 segundo)
  
  digitalWrite(PIN_LED, LOW);  // Apaga el LED (0V)
  delay(1000);                 // Espera 1 segundo
}
```

---

### Resumen
* `pinMode()` debe ejecutarse siempre dentro de `setup()`.
* `digitalWrite()` conmuta el estado de salida entre $5\text{ V}$ (`HIGH`) y $0\text{ V}$ (`LOW`).
