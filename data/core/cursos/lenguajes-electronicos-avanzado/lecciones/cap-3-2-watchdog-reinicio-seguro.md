### El Watchdog del bucle principal (`enableLoopWDT()`)

En `setup()` de `src/main.cpp`, el firmware habilita `enableLoopWDT()`. Si `loop()` tarda demasiado en dar una vuelta (por un bloqueo accidental o bucle infinito), el *Task Watchdog Timer* reinicia el ESP32 automáticamente.

### Supervisión de la tarea de red (`esta_colgada()`)

Como la tarea de red corre en Core 0 de forma independiente, actualiza periódicamente `last_heartbeat_ms_` (variable `std::atomic<std::uint32_t>`). Desde `loop()`, el orquestador verifica si esa tarea dejó de responder:

```cpp
if (telemetry_gateway.esta_colgada()) {
    Serial.println("[MQTT] Error critico: tarea de red sin respuesta (>120 s); reiniciando");
    Serial.flush();
    ESP.restart();
}
```

Internamente, `esta_colgada()` comprueba si falló la creación de la cola/tarea (`init_fallida_`) o si `heartbeat_vencido(millis(), last_heartbeat_ms_.load(), 120000U)` es verdadero.

### Regla arquitectónica: reinicios solo en la raíz

La regla 5 del proyecto, controlada por `verificar.sh`, prohíbe llamar a `ESP.restart()` desde módulos internos (`metrologia`, `telemetria`, `conexion` o `placa/`). Solo `src/main.cpp` puede decidir reiniciar el microcontrolador.

### Micro-desafío práctico

> Revisá por qué el umbral de supervisión de la tarea de red es de `120 s` frente a las esperas máximas de conexión TCP/MQTT y NTP.

### Resumen

- `enableLoopWDT()` protege a `loop()` contra bloqueos.
- `last_heartbeat_ms_` atómico + `heartbeat_vencido()` permiten detectar cuelgues de la tarea de red sin falsos positivos.
- Todo reinicio (`ESP.restart()`) se centraliza en `src/main.cpp`.
