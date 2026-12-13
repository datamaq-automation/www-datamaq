### Control Remoto de Marcha, Parada y Setpoint de Velocidad del VFD

Además de monitorear variables, la interfaz Modbus RS485 nos permite controlar la marcha del motor y ajustar su referencia de frecuencia (setpoint de velocidad) escribiendo en los registros de control del variador.

#### Registros de Comando en Modbus (Función `0x06`)

* **Registro de Comando (`0x2000`):**
  * `0x0001`: Comando de MARCHA Adelante (FORWARD RUN).
  * `0x0002`: Comando de PARADA (STOP).
  * `0x0005`: Comand de MARCHA Inversa (REVERSE RUN).
* **Registro de Setpoint de Frecuencia (`0x1000`):**
  * Valor de frecuencia multiplicado por 100 ($3000 = 30.00\text{ Hz}$, $5000 = 50.00\text{ Hz}$).

```cpp
#include <ModbusMaster.h>

extern ModbusMaster vfdNode;

// Establece la velocidad del motor en Hz (ej: 45.5 Hz)
bool fijarFrecuenciaVFD(float frecuenciaHz) {
  uint16_t valorModbus = (uint16_t)(frecuenciaHz * 100);
  uint8_t result = vfdNode.writeSingleRegister(0x1000, valorModbus);
  return (result == vfdNode.ku8MBSuccess);
}

// Arranca el motor
bool arrancarMotor() {
  uint8_t result = vfdNode.writeSingleRegister(0x2000, 0x0001); // RUN
  return (result == vfdNode.ku8MBSuccess);
}

// Detiene el motor
bool detenerMotor() {
  uint8_t result = vfdNode.writeSingleRegister(0x2000, 0x0002); // STOP
  return (result == vfdNode.ku8MBSuccess);
}
```

---

### Resumen
* La función Modbus `0x06` (`writeSingleRegister`) actualiza de forma instantánea el estado del variador.
* Permite integrar recetas de velocidad automatizadas coordinadas con la temperatura o señales externas del proceso.
