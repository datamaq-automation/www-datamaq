### Comunicación Serie UART y Monitor Serie

La comunicación serie asíncrona (UART) permite enviar y recibir datos entre la placa Arduino Uno y la computadora a través del cable USB. Es la herramienta principal para la depuración de software y telemetría básica.

#### Funciones Principales de `Serial`

* `Serial.begin(9600)`: Inicializa el puerto serie a $9600\text{ baudios}$ (bits por segundo).
* `Serial.print(valor)`: Envía datos formateados sin salto de línea.
* `Serial.println(valor)`: Envía datos formateados seguidos de un salto de línea (`\r\n`).

```cpp
const int PIN_POTENCIOMETRO = A0;

void setup() {
  Serial.begin(9600); // Inicializa puerto serie a 9600 baudios
}

void loop() {
  int lecturaADC = analogRead(PIN_POTENCIOMETRO);
  float voltaje = lecturaADC * (5.0 / 1023.0);
  
  Serial.print("Valor ADC: ");
  Serial.print(lecturaADC);
  Serial.print(" | Voltaje: ");
  Serial.print(voltaje);
  Serial.println(" V");
  
  delay(500);
}
```

---

### Resumen
* `Serial.begin(9600)` debe invocarse dentro de `setup()`.
* `Serial.println()` imprime variables y cadenas permitiendo monitorear las lecturas en tiempo real desde el Monitor Serie del Arduino IDE.
