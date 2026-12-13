### Entradas Digitales y Resistencias Pull-Up

Para detectar el estado de sensores digitales o pulsadores mecánicos, configuramos un pin GPIO como entrada mediante `digitalRead(pin)`.

#### El problema del pin flotante y `INPUT_PULLUP`

Si dejamos un pin de entrada desconectado o en circuito abierto, la impedancia de entrada provocará lecturas erráticas (ruido). Para evitar colocar resistencias físicas externas, el microcontrolador ATmega328P posee resistencias de **pull-up internas** habilitables por software.

```cpp
const int PIN_BOTON = 2;
const int PIN_LED = 13;

void setup() {
  pinMode(PIN_BOTON, INPUT_PULLUP); // Activa resistencia pull-up interna
  pinMode(PIN_LED, OUTPUT);
}

void loop() {
  int estado = digitalRead(PIN_BOTON);
  
  // Al presionar el botón conectado a masa (GND), digitalRead devuelve LOW (0)
  if (estado == LOW) {
    digitalWrite(PIN_LED, HIGH); // Enciende el LED
  } else {
    digitalWrite(PIN_LED, LOW);  // Apaga el LED
  }
}
```

---

### Resumen
* `INPUT_PULLUP` mantiene el pin en nivel alto ($5\text{ V}$) cuando no está pulsado.
* Al conectar el pulsador a masa ($GND$), la lectura pasa a `LOW` cuando se presiona.
