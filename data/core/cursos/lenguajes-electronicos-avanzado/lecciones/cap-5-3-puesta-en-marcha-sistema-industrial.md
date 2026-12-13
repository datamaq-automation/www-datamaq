### Integración Final y Puesta en Marcha del Sistema Industrial

En esta lección integramos el módulo de **Control de Temperatura** y la **Telemetría Modbus RS485 del Variador de Velocidad** en una arquitectura de software completa y no bloqueante sobre el microcontrolador Arduino Uno.

#### Estructura Integrada del Sketch C/C++

```cpp
#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <ModbusMaster.h>
#include <MAX6675.h>

// Definiciones de hardware
const int PIN_MAX485_DE_RE = 4;
const int PIN_RELE_CALEFACCION = 8;
const float SETPOINT_TEMP = 65.0;
const float HISTERESIS_TEMP = 2.0;

// Objetos de periféricos
ModbusMaster vfd;
LiquidCrystal_I2C lcd(0x27, 16, 2);

// Variables globales de proceso
float tempProceso = 0.0;
float frecuenciaMotor = 0.0;
float corrienteMotor = 0.0;

unsigned long tUltimaLecturaTemp = 0;
unsigned long tUltimaLecturaVFD = 0;

void preTransmission() { digitalWrite(PIN_MAX485_DE_RE, HIGH); }
void postTransmission() { digitalWrite(PIN_MAX485_DE_RE, LOW); }

void setup() {
  pinMode(PIN_MAX485_DE_RE, OUTPUT);
  pinMode(PIN_RELE_CALEFACCION, OUTPUT);
  digitalWrite(PIN_MAX485_DE_RE, LOW);
  digitalWrite(PIN_RELE_CALEFACCION, LOW);
  
  Serial.begin(9600);
  vfd.begin(1, Serial);
  vfd.preTransmission(preTransmission);
  vfd.postTransmission(postTransmission);
  
  lcd.init();
  lcd.backlight();
  lcd.setCursor(0, 0);
  lcd.print("DataMaq Control");
  lcd.setCursor(0, 1);
  lcd.print("Iniciando...");
  delay(1000);
}

void loop() {
  unsigned long tAhora = millis();

  // Tarea 1: Control de Temperatura cada 1000 ms
  if (tAhora - tUltimaLecturaTemp >= 1000) {
    tUltimaLecturaTemp = tAhora;
    // Simulación / lectura de sensor de temperatura
    tempProceso = analogRead(A0) * (100.0 / 1023.0);
    
    // Algoritmo de control ON/OFF con histéresis
    if (tempProceso < (SETPOINT_TEMP - HISTERESIS_TEMP)) {
      digitalWrite(PIN_RELE_CALEFACCION, HIGH);
    } else if (tempProceso > (SETPOINT_TEMP + HISTERESIS_TEMP)) {
      digitalWrite(PIN_RELE_CALEFACCION, LOW);
    }
  }

  // Tarea 2: Telemetría Modbus RS485 VFD cada 500 ms
  if (tAhora - tUltimaLecturaVFD >= 500) {
    tUltimaLecturaVFD = tAhora;
    uint8_t res = vfd.readHoldingRegisters(0x2001, 2);
    if (res == vfd.ku8MBSuccess) {
      frecuenciaMotor = vfd.getResponseBuffer(0) / 100.0;
      corrienteMotor = vfd.getResponseBuffer(1) / 10.0;
    }
    
    // Actualización de pantalla LCD local
    lcd.setCursor(0, 0);
    lcd.print("Temp: "); lcd.print(tempProceso, 1); lcd.print(" C   ");
    lcd.setCursor(0, 1);
    lcd.print("Hz: "); lcd.print(frecuenciaMotor, 1);
    lcd.print(" A: "); lcd.print(corrienteMotor, 1);
  }
}
```

---

### Resumen
* Se logró un sistema integrado multitarea no bloqueante en C/C++.
* La combinación de control térmico local y captura de variables por RS485 constituye la base del monitoreo industrial y retrofit IoT.
