### Adquisición y Acondicionado de Sensores de Temperatura

En procesos industriales, la medición de temperatura se realiza mediante sensores como termistores NTC, termoresistencias **PT100/PT1000** o termocuplas (tipos J, K).

#### 1. Termopar Tipo K con Módulo Acondicionador MAX6675

Las termocuplas tipo K generan una señal microscópica en milivolts proporcional a la diferencia de temperatura. El circuito integrado **MAX6675** realiza la compensación de junta fría y entrega la temperatura digitalizada mediante una interfaz de tres hilos SPI.

```cpp
#include <MAX6675.h> // Librería de acondicionador MAX6675

const int PIN_SO = 12;
const int PIN_CS = 10;
const int PIN_SCK = 13;

MAX6675 termocupla(PIN_SCK, PIN_CS, PIN_SO);

void setup() {
  Serial.begin(9600);
  delay(500); // Estabilización del chip
}

void loop() {
  float tempC = termocupla.readCelsius();
  
  if (isnan(tempC)) {
    Serial.println("Error: Termocupla desconectada o abierta.");
  } else {
    Serial.print("Temperatura de Proceso: ");
    Serial.print(tempC);
    Serial.println(" °C");
  }
  
  delay(1000);
}
```

---

### Resumen
* Los módulos dedicados como el MAX6675 resuelven el acondicionamiento analógico de precisión en termocuplas K.
* Se debe verificar siempre la integridad del sensor en código (`isnan()` o rangos out-of-bounds) antes de alimentar un control térmico.
