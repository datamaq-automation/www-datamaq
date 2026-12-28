### Objetivo de la clase de repaso (2 horas)

Antes de la **Evaluación del 2.do Cuatrimestre**, integramos toda la arquitectura del firmware en ESP32 desde la lectura SPI hasta el broker MQTT sobre TLS.

### Ejes de repaso

1. **Concurrencia y confiabilidad:** tarea de red FreeRTOS en Core 0 (`xTaskCreatePinnedToCore`), cola fija sin bloqueo (`xQueueSend(..., 0)`), `enableLoopWDT()` en `setup()` y reinicio centralizado en `src/main.cpp` cuando `esta_colgada()` supera `120 s`.
2. **Seguridad y protocolos de red:** sincronización SNTP previa a TLS (`EsperandoHora`), DNS asíncrono (`dns_gethostbyname`), `WiFiClientSecure` en puerto `8883` con `CA_CERT_ISRG_ROOT_X1` (sin `setInsecure()`), `PubSubClient` con LWT y tópicos `aula/medidores/<device_id>/{instantanea,acumulada,estado}`.
3. **Composición y operación segura:** inyección de dependencias en `main.cpp`, parámetros en `config.hpp`, credenciales en `secretos.hpp` fuera de git y validación completa (`verificar.sh`, `pio test -e native`, `esp32_demo`, `esp32_spi`).

### Práctica guiada de cierre

> Seguí el ciclo de vida completo de una medición instantánea cada `5000` ms en `esp32_demo`: desde `MockMetrologyGateway`, pasando por `LeerInstantaneaUseCase`, la cola de `MqttTelemetryGateway`, `formatear_instantanea` y la publicación TLS al broker.

### Resumen

- Integraste las 4 capas de arquitectura limpia desde el código puro en PC hasta el firmware concurrente y seguro en ESP32.
- Con este repaso quedás listo para rendir la **Evaluación del 2.do Cuatrimestre**.
