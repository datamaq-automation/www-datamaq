### Por qué aislar la red en su propia tarea FreeRTOS

Las operaciones de red en ESP32 (handshake TLS, conexión TCP, escritura en socket cuando un broker no responde) pueden bloquear varios segundos. Si corrieran en el mismo bucle que `loop()`, podrían disparar el *watchdog* y reiniciar el equipo una y otra vez.

### Arquitectura de dos tareas y cola fija (`QueueHandle_t`)

En `src/placa/mqtt/mqtt_telemetry_gateway.hpp`, `MqttTelemetryGateway` separa el trabajo entre los dos núcleos del ESP32:
- **Core 1 (`loop()`):** lee el módulo de medición (o el mock) y llama a `publicar_instantanea()` / `publicar_acumulada()`, que solo encolan el `TelemetryQueueItem` mediante `xQueueSend(..., 0)` (espera `0` ticks: si la cola está llena, descarta sin bloquear).
- **Core 0 (`network_task_entry`):** creada con `xTaskCreatePinnedToCore`, drena la cola (`drain_queue()`) y es la **única** tarea que toca `WiFiClientSecure` y `PubSubClient`.

```cpp
struct TelemetryQueueItem {
    TelemetryKind kind;
    union {
        metrologia::domain::MedicionInstantanea instantanea;
        metrologia::domain::EnergiaAcumulada acumulada;
    };
};
```

> Usar una `union` dentro de `TelemetryQueueItem` permite enviar tanto instantáneas como acumuladas por la misma cola con tamaño fijo en RAM.

### Micro-desafío práctico

> Explicá qué ocurriría con el *watchdog* de `loop()` si `publicar_instantanea` llamara directamente a `mqtt_client_.publish(...)` en lugar de usar `xQueueSend(..., 0)`.

### Resumen

- FreeRTOS permite correr `loop()` y la pila de red en tareas independientes.
- Una cola de tamaño fijo sin bloqueo desacopla la adquisición de mediciones de las latencias de Internet.
