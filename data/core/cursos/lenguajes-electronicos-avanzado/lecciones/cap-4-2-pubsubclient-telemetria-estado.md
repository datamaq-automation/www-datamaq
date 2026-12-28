### Cliente `PubSubClient` y publicación desde la cola

Una vez establecida la sesión TLS sobre `WiFiClientSecure`, `MqttTelemetryGateway` conecta `PubSubClient` usando:
- `broker_host` (por ejemplo `mqtt.example.com`, reemplazalo por tu broker de prueba) y `broker_port` (`8883`).
- `device_id` (`equipo-01`), usuario y contraseña desde `Secretos`.
- **Last Will and Testament (LWT):** si el equipo pierde conexión abruptamente, el broker publica automáticamente el estado offline en el tópico `aula/medidores/<device_id>/estado`. Al conectarse con éxito, `publish_online_status()` publica el estado online.

### Despacho de instantáneas y acumuladas

Cuando `drain_queue()` extrae un `TelemetryQueueItem`, `publish_item()` formatea tópico y payload JSON usando las funciones puras de `telemetria::adapters`:

- `formatear_topico` + `formatear_instantanea` -> tópico `aula/medidores/<device_id>/instantanea` (cada `5000` ms).
- `formatear_topico` + `formatear_acumulada` -> tópico `aula/medidores/<device_id>/acumulada` (cada `60000` ms).

```cpp
// En loop() de main.cpp:
if (now - last_instantaneous_read_ms >= Config::MQTT::REPORT_INTERVAL_INST_MS) {
    last_instantaneous_read_ms = now;
    const auto res = leer_instantanea_uc.execute();
    // Si res.publicado es true, el dato entró en la cola (encolado).
}
```

### Micro-desafío práctico

> Definí en `src/config.hpp` los intervalos de publicación y calculá cuántos mensajes por minuto genera un equipo.

### Resumen

- `PubSubClient` opera exclusivamente dentro de la tarea de red en Core 0 sobre el socket TLS.
- `formatear_instantanea` y `formatear_acumulada` reutilizan en el ESP32 exactamente el mismo código probado en PC.
