### Diagnóstico por consola serie y separación hardware/lógica

Al arrancar en `setup()`, `main.cpp` inicializa el bus SPI (o `MockMetrologyGateway` si compila `esp32_demo`) y llama a `ping()`, que envía `ComandoMedidor::Saludo` y espera como respuesta `kInicioTrama`:

```cpp
Serial.print("[SPI] Saludo al modulo de medicion... ");
Serial.println(metrology_gateway.ping() ? "responde" : "sin respuesta");
```

### Cómo aislar fallas en un sistema Dual-MCU

Cuando una lectura no se publica en el broker MQTT, la arquitectura modular permite diagnosticar en orden:
1. **Capa SPI (`SpiMetrologyGateway`):** ¿responde `ping()`?
2. **Capa adaptador (`trama_medidor`):** ¿coinciden tamaño, inicio, tipo y verificación?
3. **Capa dominio (`mediciones`):** ¿están `grid_frequency_hz` entre `45..65` Hz y `system_power_factor` entre `-1..1`?
4. **Capa telemetría (`MqttTelemetryGateway`):** ¿el dato entró en la cola y la tarea de red está conectada?

### Una segunda placa como módulo de medición

Para practicar sin tensión de red, una segunda placa puede hacer de esclavo SPI y responder tramas con valores inventados. Las dos placas deben trabajar al mismo nivel lógico (**3,3 V** en el ESP32) y compartir **GND**.

> Medir la red eléctrica real exige aislación, protecciones y personal calificado. En este curso todas las mediciones son simuladas.

### Micro-desafío práctico

> Compilá ambos entornos (`pio run -e esp32_demo` y `pio run -e esp32_spi`) y compará qué gateway de metrología usa cada uno. Después desconectá MISO y anotá en qué capa se detecta la falla.

### Resumen

- El saludo inicial permite detectar de inmediato problemas de cableado o alimentación del módulo.
- Dividir en capas facilita aislar si una falla es eléctrica (SPI), de protocolo (trama), de dominio (rango) o de red (MQTT).
