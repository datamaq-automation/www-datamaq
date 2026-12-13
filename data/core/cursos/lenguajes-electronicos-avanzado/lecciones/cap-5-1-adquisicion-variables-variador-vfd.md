### Proyecto Integrador: Adquisición de Variables en un Variador de Velocidad (VFD)

Un **Variador de Frecuencia / Velocidad (VFD)** controla la velocidad y torque de motores de inducción trifásicos. Mediante su puerto RS485 nativo podemos consultar sus variables operativas en tiempo real.

#### Mapeo de Registros Modbus del Variador

| Variable | Dirección de Registro | Unidades / Factor de Escala |
|---|---|---|
| Frecuencia de Salida | `0x2001` (u 8193) | $0.01\text{ Hz}$ ($5000 = 50.00\text{ Hz}$) |
| Corriente de Motor | `0x2002` | $0.1\text{ A}$ ($25 = 2.5\text{ A}$) |
| Tensión de Bus DC | `0x2003` | $1.0\text{ V}$ ($310 = 310\text{ V}$) |

#### Lectura con Librería ModbusMaster en C/C++

```cpp
#include <ModbusMaster.h>

const int PIN_MAX485_DE_RE = 4;
ModbusMaster vfdNode;

void preTransmission() {
  digitalWrite(PIN_MAX485_DE_RE, HIGH);
}

void postTransmission() {
  digitalWrite(PIN_MAX485_DE_RE, LOW);
}

void setup() {
  pinMode(PIN_MAX485_DE_RE, OUTPUT);
  digitalWrite(PIN_MAX485_DE_RE, LOW);
  
  Serial.begin(9600);
  vfdNode.begin(1, Serial); // Dirección esclavo Modbus ID 1
  vfdNode.preTransmission(preTransmission);
  vfdNode.postTransmission(postTransmission);
}

void leerVariablesVFD() {
  uint8_t result = vfdNode.readHoldingRegisters(0x2001, 3);
  if (result == vfdNode.ku8MBSuccess) {
    float frecuencia = vfdNode.getResponseBuffer(0) / 100.0;
    float corriente = vfdNode.getResponseBuffer(1) / 10.0;
    float busDC = vfdNode.getResponseBuffer(2);
    
    Serial.print("Frecuencia VFD: "); Serial.print(frecuencia); Serial.println(" Hz");
    Serial.print("Corriente Motor: "); Serial.print(corriente); Serial.println(" A");
    Serial.print("Voltaje Bus DC: "); Serial.print(busDC); Serial.println(" V");
  }
}
```

---

### Resumen
* La librería `ModbusMaster` abstrae el armado de tramas y la verificación CRC.
* Las variables leídas del VFD permiten realizar supervisión y diagnóstico preventivo del motor eléctrico.
