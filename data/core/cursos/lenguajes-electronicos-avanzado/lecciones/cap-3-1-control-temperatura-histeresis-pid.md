### Algoritmos de Control: ON/OFF con Histéresis y Lazo PID

Un control de temperatura industrial debe encender y apagar los elementos calefactores (resistencias, quemadores) o de enfriamiento de forma segura.

#### 1. Control ON/OFF con Histéresis

El algoritmo ON/OFF simple conmuta de forma errática cerca del valor de consigna (setpoint). Para evitar el desgaste mecánico acelerado de contactores o relés, se introduce una **banda de histéresis** ($\pm \Delta T$):

```cpp
const float SETPOINT = 75.0; // Temperatura deseada en °C
const float HISTERESIS = 2.0; // Banda muerta de 2°C
const int PIN_RELE = 8;

void controlarTemperatura(float tempActual) {
  // Encendido: cuando la temperatura cae por debajo de (Setpoint - Histéresis)
  if (tempActual < (SETPOINT - HISTERESIS)) {
    digitalWrite(PIN_RELE, HIGH); // Activa calefacción
  }
  // Apagado: cuando la temperatura supera (Setpoint + Histéresis)
  else if (tempActual > (SETPOINT + HISTERESIS)) {
    digitalWrite(PIN_RELE, LOW);  // Apaga calefacción
  }
}
```

#### 2. Máquina de Estados Finitos (FSM) para el Controlador

Organizamos el comportamiento del controlador en estados claros (`ESTADO_STANDBY`, `ESTADO_CALENTANDO`, `ESTADO_ALERTA_SOBRETEMPERATURA`):

```cpp
enum EstadoControl { STANDBY, CALENTANDO, ALERTA };
EstadoControl estadoActual = STANDBY;

void gestionarFSM(float temp) {
  switch (estadoActual) {
    case STANDBY:
      if (temp < (SETPOINT - HISTERESIS)) estadoActual = CALENTANDO;
      break;
    case CALENTANDO:
      if (temp > (SETPOINT + HISTERESIS)) estadoActual = STANDBY;
      if (temp > 100.0) estadoActual = ALERTA; // Protección por sobretemperatura
      break;
    case ALERTA:
      digitalWrite(PIN_RELE, LOW);
      Serial.println("ALERTA: Sobretemperatura crítica.");
      break;
  }
}
```

---

### Resumen
* La **histéresis** protege los actuadores eléctricos creando una zona neutra de estabilidad.
* Las **FSM** organizan el flujo de control industrial previniendo estados indeterminados.
