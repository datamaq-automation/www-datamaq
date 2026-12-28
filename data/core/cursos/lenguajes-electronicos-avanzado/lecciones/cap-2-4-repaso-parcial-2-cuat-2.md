### Objetivo de la clase de repaso (2 horas)

Antes del **Parcial 2 del 2.do Cuatrimestre**, integramos la programación no bloqueante, la máquina de estados pura y la comunicación física por bus SPI.

### Ejes de repaso

1. **Temporización y detección de cuelgues:** resta sin signo `now - last >= intervalo` ante *wrap-around* de `millis()` y lógica de `heartbeat_vencido()` (`delta > 0x7FFFFFFFU`).
2. **Máquina de estados (`GestionarConexion`):** estados (`Init`, `WifiConnecting`, `EsperandoHora`, `MqttConnecting`, `MqttConnected`, `WaitRetry`), timeouts (WiFi 15 s, NTP 60 s, retry 5 s), `DnsEnCurso` y pruebas deterministas en `reconexion_test.cpp`.
3. **Bus SPI (`placa/spi`):** `ArduinoSpiBus` (SCLK, MISO, MOSI, CS), `SpiMetrologyGateway`, saludo inicial con `ping()` y pausa entre comando y respuesta.

### Práctica guiada para resolver antes del parcial

> Simulá paso a paso en una tabla de estados cómo evoluciona `GestionarConexion` desde `Init` hasta `MqttConnected`, incluyendo un timeout de NTP a los 60 s y una caída posterior de WiFi.

### Resumen

- Separar la máquina de estados pura del driver SPI permite testear tiempos críticos en PC y aislar fallas en placa.
- Con este repaso quedás listo para rendir el **Parcial 2 del 2.do Cuatrimestre**.
