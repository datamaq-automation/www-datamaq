### Protocolo Modbus RTU: Tramas y Verificación CRC16

**Modbus RTU** es el protocolo de capa de aplicación estándar sobre redes RS485 en la industria. Sigue la arquitectura **Maestro - Esclavo**: solo el Maestro inicia las peticiones y los Esclavos (PLCs, Variadores de Velocidad, instrumentos) responden.

#### Estructura de una Trama Modbus RTU

| Dirección Esclavo (1 Byte) | Código Función (1 Byte) | Datos de la Petición (N Bytes) | Checksum CRC16 (2 Bytes) |
|---|---|---|---|
| `0x01` | `0x03` (Read Holding Regs) | Reg Inicio + Cantidad | CRC Low + CRC High |

#### Códigos de Función Principales
* `0x03`: Leer registros de almacenamiento (Holding Registers - 16 bits).
* `0x06`: Escribir un registro individual (Single Register - 16 bits).

#### Cálculo de Verificación CRC16 en C/C++

El campo **CRC16** (Cyclic Redundancy Check) asegura la integridad de la trama:

```cpp
uint16_t calcularCRC16(uint8_t *buffer, uint8_t longitud) {
  uint16_t crc = 0xFFFF;
  for (int pos = 0; pos < longitud; pos++) {
    crc ^= (uint16_t)buffer[pos];
    for (int i = 8; i != 0; i--) {
      if ((crc & 0x0001) != 0) {
        crc >>= 1;
        crc ^= 0xA001; // Polinomio Modbus
      } else {
        crc >>= 1;
      }
    }
  }
  return crc;
}
```

---

### Resumen
* Modbus RTU transmite bytes binarios compactos con checksum CRC16.
* La función `0x03` lee mediciones y `0x06` permite cambiar parámetros del variador de frecuencia.
