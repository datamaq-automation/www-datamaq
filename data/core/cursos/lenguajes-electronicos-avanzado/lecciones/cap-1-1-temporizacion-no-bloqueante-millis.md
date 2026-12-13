### Temporización No Bloqueante en C/C++: `millis()`

En aplicaciones de automatización y control industrial, el uso de la función `delay()` está estrictamente **prohibido** porque detiene por completo la ejecución del procesador. Si la CPU está bloqueada en un `delay()`, no puede responder a entradas de emergencia, lecturas de sensores ni tramas de comunicación serie.

#### Uso de `millis()` para Tareas Multitarea

La función `millis()` devuelve la cantidad de milisegundos transcurridos desde que se encendió el Arduino Uno (usando un temporizador por interrupción de hardware).

```cpp
unsigned long tiempoAnteriorLectura = 0;
const unsigned long INTERVALO_LECTURA = 500; // 500 ms (2 Hz)

void setup() {
  Serial.begin(9600);
}

void loop() {
  unsigned long tiempoActual = millis();

  // Verifica si transcurrió el intervalo sin bloquear la CPU
  if (tiempoActual - tiempoAnteriorLectura >= INTERVALO_LECTURA) {
    tiempoAnteriorLectura = tiempoActual;
    
    // Tarea periódica: lectura de sensor
    int valorSensor = analogRead(A0);
    Serial.print("Sensor industrial:");
    Serial.println(valorSensor);
  }

  // El resto del bucle se ejecuta miles de veces por segundo
}
```

---

### Resumen
* `millis()` permite ejecutar tareas periódicas no bloqueantes.
* Mantiene el sistema responsivo para procesar comunicaciones RS485 e interrupciones de seguridad.
